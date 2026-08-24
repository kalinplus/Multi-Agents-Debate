import os
import openai
import backoff
import time
import random
from openai.error import RateLimitError, APIError, ServiceUnavailableError, APIConnectionError
from .openai_utils import OutOfQuotaException, AccessTerminatedException
from .openai_utils import num_tokens_from_string, model2max_context

DEBUG = os.environ.get("MAD_DEBUG", "").lower() in ("1", "true", "yes")

support_models = ['gpt-3.5-turbo', 'gpt-3.5-turbo-0301', 'gpt-4', 'gpt-4-0314', 'gpt-5', 'gpt-5.1', 'gpt-5.2', 'openai/gpt-5', 'openai/gpt-5.1', 'openai/gpt-5.1-instant', 'openai/gpt-5.1-thinking', 'openai/gpt-5.2', 'openai/gpt-5-mini', 'openai/gpt-5.4', 'openai/gpt-4.1', 'openai/gpt-4.1-mini', 'anthropic/claude-sonnet-4.5', 'deepseek-v4-flash', 'deepseek-v4-pro', 'kimi-k2.5', 'kimi-k2.6', 'glm-5.1', 'glm-5.2', 'qwen3.5-35b-a3b', 'qwen3.5-122b-a10b', 'qwen3.5-397b-a17b', 'qwen3-8b', 'qwen3-14b', 'qwen3-32b', 'qwen3-235b-a22b']

# Models served via Alibaba DashScope (Bailian) OpenAI-compatible gateway.
DASHSCOPE_PREFIXES = ("qwen3", "deepseek-v4", "kimi", "glm-")


def resolve_credentials(model_name, api_key=None, base_url=None):
    """Route credentials by model: DashScope models -> DASHSCOPE_* (fallback OPENAI_*), else OPENAI_*."""
    if model_name.startswith(DASHSCOPE_PREFIXES):
        api_key = api_key or os.environ.get("DASHSCOPE_API_KEY") or os.environ.get("OPENAI_API_KEY")
        base_url = base_url or os.environ.get("DASHSCOPE_BASE_URL") or os.environ.get("OPENAI_BASE_URL")
    else:
        api_key = api_key or os.environ.get("OPENAI_API_KEY")
        base_url = base_url or os.environ.get("OPENAI_BASE_URL")
    return api_key, base_url


class Agent:
    def __init__(self, model_name: str, name: str, temperature: float, sleep_time: float=0, base_url: str=None, reasoning_effort: str=None) -> None:
        """Create an agent

        Args:
            model_name(str): model name
            name (str): name of this agent
            temperature (float): higher values make the output more random, while lower values make it more focused and deterministic
            sleep_time (float): sleep because of rate limits
            base_url (str): custom base url for openai api
            reasoning_effort (str): reasoning effort level (e.g. "none", "low", "medium", "high")
        """
        self.model_name = model_name
        self.name = name
        self.temperature = temperature
        self.memory_lst = []
        self.sleep_time = sleep_time
        self.base_url = base_url
        self.reasoning_effort = reasoning_effort
        self.last_thinking = None
        # Per-call API usage (prompt/completion/total tokens) and running sum.
        # Populated from response['usage']; lets callers account inference cost
        # including the hidden reasoning tokens that are absent from saved text.
        self.last_usage = None
        self.total_usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}

    @backoff.on_exception(backoff.expo, (RateLimitError, APIError, ServiceUnavailableError, APIConnectionError), max_tries=3, on_backoff=lambda details: print(f"[DEBUG] {details.get('exception', '')}") if DEBUG else None)
    def query(self, messages: "list[dict]", max_tokens: int, api_key: str, temperature: float, base_url: str=None) -> str:
        """make a query

        Args:
            messages (list[dict]): chat history in turbo format
            max_tokens (int): max token in api call
            api_key (str): openai api key
            temperature (float): sampling temperature
            base_url (str): custom base url for openai api

        Raises:
            OutOfQuotaException: the apikey has out of quota
            AccessTerminatedException: the apikey has been ban

        Returns:
            str: the return msg
        """
        time.sleep(self.sleep_time)
        assert self.model_name in support_models, f"Not support {self.model_name}. Choices: {support_models}"
        _base_url = base_url or self.base_url
        if DEBUG:
            print(f"[DEBUG] {self.name} calling API: model={self.model_name}, base_url={_base_url}, max_tokens={max_tokens}, temperature={temperature}")
        try:
            if self.model_name in support_models:
                kwargs = dict(
                    model=self.model_name,
                    messages=messages,
                    temperature=temperature,
                    api_key=api_key,
                    api_base=_base_url,
                )
                if max_tokens is not None:
                    kwargs["max_tokens"] = max_tokens
                # Open-weight / domestic models served via OpenAI-compatible endpoints
                # (Alibaba Bailian/DashScope: qwen3.5 MoE). Standard chat completion: keep
                # max_tokens, send no max_completion_tokens / OpenAI-style reasoning params.
                is_dashscope = self.model_name.startswith(DASHSCOPE_PREFIXES)
                if is_dashscope:
                    # DashScope OpenAI-compatible gateway: standard chat completion (keep max_tokens).
                    # qwen3 / deepseek-v4 / glm-5 default to thinking mode (output lands in
                    # reasoning_content, leaving content empty). Disable it via DashScope's unified
                    # enable_thinking flag so content carries the JSON verdict.
                    if self.model_name.startswith(("qwen3", "deepseek-v4", "glm-", "kimi")):
                        kwargs["enable_thinking"] = False
                else:
                    # newer models require max_completion_tokens instead of max_tokens
                    if self.model_name >= "gpt-5" or self.model_name.startswith("openai/"):
                        kwargs.pop("max_tokens")
                        if max_tokens is not None:
                            kwargs["max_completion_tokens"] = max_tokens
                    if self.reasoning_effort is not None:
                        # summary="auto" surfaces the reasoning trace in message['reasoning'];
                        # only valid with a real effort level (effort="none" skips reasoning).
                        reasoning = {"effort": self.reasoning_effort}
                        if self.reasoning_effort != "none":
                            reasoning["summary"] = "auto"
                        kwargs["reasoning"] = reasoning
                response = openai.ChatCompletion.create(**kwargs)
                message = response['choices'][0]['message']
                self.last_thinking = message.get('reasoning_content') or message.get('reasoning') or None
                gen = message['content']
                usage = response.get("usage")
                if usage:
                    self.last_usage = usage
                    self.total_usage["prompt_tokens"] += usage.get("prompt_tokens", 0)
                    self.total_usage["completion_tokens"] += usage.get("completion_tokens", 0)
                    self.total_usage["total_tokens"] += usage.get("total_tokens", 0)
            if DEBUG:
                print(f"[DEBUG] {self.name} API response ({len(gen)} chars): {gen[:200]}")
            return gen

        except RateLimitError as e:
            if "You exceeded your current quota, please check your plan and billing details" in e.user_message:
                raise OutOfQuotaException(api_key)
            elif "Your access was terminated due to violation of our policies" in e.user_message:
                raise AccessTerminatedException(api_key)
            else:
                raise e

    def set_meta_prompt(self, meta_prompt: str):
        """Set the meta_prompt

        Args:
            meta_prompt (str): the meta prompt
        """
        self.memory_lst.append({"role": "system", "content": f"{meta_prompt}"})

    def add_event(self, event: str):
        """Add an new event in the memory

        Args:
            event (str): string that describe the event.
        """
        self.memory_lst.append({"role": "user", "content": f"{event}"})

    def add_memory(self, memory: str):
        """Monologue in the memory

        Args:
            memory (str): string that generated by the model in the last round.
        """
        self.memory_lst.append({"role": "assistant", "content": f"{memory}"})
        print(f"----- {self.name} -----\n{memory}\n")

    def ask(self, temperature: float=None):
        """Query for answer

        Args:
        """
        # TODO: model2max_context may be out-of-date today. 
        # Generally, model models like gpt-5 or higher version should have much larger context window. (e.g., 200k), quite enough for debating. 
        # No need to understand or implement the token counting any more.
        if self.model_name in model2max_context:
            num_context_token = sum([num_tokens_from_string(m["content"], self.model_name) for m in self.memory_lst])
            max_token = model2max_context[self.model_name] - num_context_token
        else:
            max_token = None
        # Open models via Bailian/DashScope: cap output tokens — without model2max_context the
        # provider default max_tokens is large and weak models stall on very long analyses.
        if self.model_name.startswith(DASHSCOPE_PREFIXES):
            max_token = 4096 if max_token is None else min(max_token, 4096)
        return self.query(self.memory_lst, max_token, api_key=self.openai_api_key, temperature=temperature if temperature else self.temperature, base_url=self.base_url)

