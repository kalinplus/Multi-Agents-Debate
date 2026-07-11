import tiktoken


model2max_context = {
    "gpt-4": 7900,
    "gpt-4-0314": 7900,
    "gpt-3.5-turbo-0301": 3900,
    "gpt-3.5-turbo": 3900,
    "text-davinci-003": 4096,
    "text-davinci-002": 4096,
    "gpt-5": 128000,
    "gpt-5.1": 128000,
    "gpt-5.2": 128000,
    "openai/gpt-5": 128000,
    "openai/gpt-5.1": 128000,
    "openai/gpt-5.1-instant": 128000,
    "openai/gpt-5.1-thinking": 128000,
    "openai/gpt-5.2": 128000,
    "openai/gpt-5-mini": 400000,
    "openai/gpt-5.4": 400000,
    "openai/gpt-4.1": 400000,
    "openai/gpt-4.1-mini": 400000,
    "anthropic/claude-sonnet-4.5": 400000,
    "deepseek-v4-flash": 393216,
    "deepseek-v4-pro": 393216,
    "kimi-k2.5": 393216,
    "kimi-k2.6": 393216,
    "glm-5.1": 393216,
    "glm-5.2": 393216,
}

class OutOfQuotaException(Exception):
    "Raised when the key exceeded the current quota"
    def __init__(self, key, cause=None):
        super().__init__(f"No quota for key: {key}")
        self.key = key
        self.cause = cause

    def __str__(self):
        if self.cause:
            return f"{super().__str__()}. Caused by {self.cause}"
        else:
            return super().__str__()

class AccessTerminatedException(Exception):
    "Raised when the key has been terminated"
    def __init__(self, key, cause=None):
        super().__init__(f"Access terminated key: {key}")
        self.key = key
        self.cause = cause

    def __str__(self):
        if self.cause:
            return f"{super().__str__()}. Caused by {self.cause}"
        else:
            return super().__str__()

def num_tokens_from_string(string: str, model_name: str) -> int:
    """Returns the number of tokens in a text string."""
    try:
        encoding = tiktoken.encoding_for_model(model_name)
    except KeyError:
        encoding = tiktoken.get_encoding("o200k_base")
    num_tokens = len(encoding.encode(string))
    return num_tokens

