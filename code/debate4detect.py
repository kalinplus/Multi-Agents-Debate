"""
MAD: Multi-Agent Debate with Large Language Models - AI Text Detection
Copyright (C) 2023  The MAD Team

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program.  If not, see <http://www.gnu.org/licenses/>.
"""


import os
import sys
import json
import argparse
from dotenv import load_dotenv
from langcodes import Language
from datetime import datetime
from tqdm import tqdm

from dataloader import DataLoader

from utils.agent import Agent
from utils.utils import compute_metrics, generate_report


NAME_LIST = [
    "Affirmative side",
    "Negative side",
    "Moderator",
]


class DebatePlayer(Agent):
    def __init__(self, model_name: str, name: str, temperature: float, openai_api_key: str, sleep_time: float, base_url: str = None, reasoning_effort: str = None) -> None:
        super(DebatePlayer, self).__init__(model_name, name, temperature, sleep_time, base_url, reasoning_effort)
        self.openai_api_key = openai_api_key


class DetectionDebate:
    def __init__(self,
            model_name: str = 'gpt-5.1',
            temperature: float = 0,
            num_players: int = 3,
            openai_api_key: str = None,
            prompts: dict = None,
            max_round: int = 3,
            sleep_time: float = 0,
            base_url: str = None,
            reasoning_effort: str = None,
            sbd_mode: bool = False
        ) -> None:
        self.model_name = model_name
        self.temperature = temperature
        self.num_players = num_players
        self.openai_api_key = openai_api_key
        self.max_round = max_round
        self.sleep_time = sleep_time
        self.base_url = base_url
        self.reasoning_effort = reasoning_effort
        self.sbd_mode = sbd_mode

        now = datetime.now()
        current_time = now.strftime("%Y-%m-%d_%H:%M:%S")
        self.save_file = {
            'start_time': current_time,
            'end_time': '',
            'model_name': model_name,
            'temperature': temperature,
            'num_players': num_players,
            'success': False,
            'source_text': '',
            'true_label': '',
            'base_verdict': '',
            'verdict': '',
            'confidence': 0.0,
            'Reason': '',
            'Supported Side': '',
            'players': {},
        }
        prompts = prompts or {}
        self.save_file.update(prompts)
        # a) fill in the template
        self.init_prompt()
        # b) run baseline analysis for a verdict 
        # NOTE: disabled because base verdict is not used in AI detect debate flow
        # if self.save_file['base_verdict'] == "":
        #     self.create_base()
        # c) create 3 agents (with different prompts) and do round-1 debate
        self.creat_agents()
        if self.sbd_mode:
            self.init_agents_sbd()
        else:
            self.init_agents()

    def init_prompt(self):
        def prompt_replace(key):
            self.save_file[key] = self.save_file[key].replace("##source_text##", self.save_file["source_text"])
        prompt_replace("base_prompt")
        prompt_replace("player_meta_prompt")
        prompt_replace("moderator_meta_prompt")
        if self.sbd_mode:
            prompt_replace("aff_opening_prompt")
            prompt_replace("neg_opening_prompt")
            prompt_replace("judge_final_prompt")
        else:
            prompt_replace("moderator_prompt")
            prompt_replace("affirmative_prompt")
            prompt_replace("negative_prompt")
            prompt_replace("judge_prompt_last2")

    def create_base(self):
        print(f"\n===== Base Analysis =====\n{self.save_file['base_prompt']}\n")
        agent = DebatePlayer(model_name=self.model_name, name='Baseline', temperature=self.temperature, openai_api_key=self.openai_api_key, sleep_time=self.sleep_time, base_url=self.base_url)
        agent.add_event(self.save_file['base_prompt'])
        base_response = agent.ask()
        agent.add_memory(base_response)
        try:
            base_result = eval(base_response)
            self.save_file['base_verdict'] = base_result.get('verdict', '')
            self.save_file['confidence'] = base_result.get('confidence', 0.0)
        except Exception:
            self.save_file['base_verdict'] = base_response
        self.save_file['players'][agent.name] = agent.memory_lst

    def creat_agents(self):
        # 3 agents only have different name here
        self.players = [
            DebatePlayer(model_name=self.model_name, name=name, temperature=self.temperature, openai_api_key=self.openai_api_key, sleep_time=self.sleep_time, base_url=self.base_url, reasoning_effort=self.reasoning_effort) for name in NAME_LIST
        ]
        self.affirmative = self.players[0]
        self.negative = self.players[1]
        self.moderator = self.players[2]

    def init_agents(self):
        self.affirmative.set_meta_prompt(self.save_file['player_meta_prompt'])
        self.negative.set_meta_prompt(self.save_file['player_meta_prompt'])
        self.moderator.set_meta_prompt(self.save_file['moderator_meta_prompt'])

        print(f"===== Debate Round-1 =====\n")
        self.affirmative.add_event(self.save_file['affirmative_prompt'])
        self.aff_ans = self.affirmative.ask()
        self.affirmative.add_memory(self.aff_ans)

        self.negative.add_event(self.save_file['negative_prompt'].replace('##aff_ans##', self.aff_ans))
        self.neg_ans = self.negative.ask()
        self.negative.add_memory(self.neg_ans)

        self.moderator.add_event(self.save_file['moderator_prompt'].replace('##aff_ans##', self.aff_ans).replace('##neg_ans##', self.neg_ans).replace('##round##', 'first'))
        self.mod_ans = self.moderator.ask()
        self.moderator.add_memory(self.mod_ans)
        self.mod_ans = eval(self.mod_ans)

    def init_agents_sbd(self):
        self.affirmative.set_meta_prompt(self.save_file['player_meta_prompt'])
        self.negative.set_meta_prompt(self.save_file['player_meta_prompt'])
        self.moderator.set_meta_prompt(self.save_file['moderator_meta_prompt'])

        print(f"===== SBD Phase 1 — Blind Opening =====\n")

        self.affirmative.add_event(self.save_file['aff_opening_prompt'])
        self.aff_opening = self.affirmative.ask()
        self.affirmative.add_memory(self.aff_opening)

        self.negative.add_event(self.save_file['neg_opening_prompt'])
        self.neg_opening = self.negative.ask()
        self.negative.add_memory(self.neg_opening)

        self.aff_rebuttals = []
        self.neg_rebuttals = []

    def round_dct(self, num: int):
        dct = {
            1: 'first', 2: 'second', 3: 'third', 4: 'fourth', 5: 'fifth', 6: 'sixth', 7: 'seventh', 8: 'eighth', 9: 'ninth', 10: 'tenth'
        }
        return dct[num]

    def save_file_to_json(self, save_path: str):
        now = datetime.now()
        current_time = now.strftime("%Y-%m-%d_%H:%M:%S")

        self.save_file['end_time'] = current_time
        json_str = json.dumps(self.save_file, ensure_ascii=False, indent=4)
        with open(save_path, 'w') as f:
            f.write(json_str)

    def run(self):
        for round in range(self.max_round - 1):
            if self.mod_ans["verdict"] != '':
                break
            else:
                print(f"===== Debate Round-{round+2} =====\n")
                self.affirmative.add_event(self.save_file['debate_prompt'].replace('##oppo_ans##', self.neg_ans))
                self.aff_ans = self.affirmative.ask()
                self.affirmative.add_memory(self.aff_ans)

                self.negative.add_event(self.save_file['debate_prompt'].replace('##oppo_ans##', self.aff_ans))
                self.neg_ans = self.negative.ask()
                self.negative.add_memory(self.neg_ans)

                self.moderator.add_event(self.save_file['moderator_prompt'].replace('##aff_ans##', self.aff_ans).replace('##neg_ans##', self.neg_ans).replace('##round##', self.round_dct(round+2)))
                self.mod_ans = self.moderator.ask()
                self.moderator.add_memory(self.mod_ans)
                self.mod_ans = eval(self.mod_ans)

        if self.mod_ans["verdict"] != '':
            self.save_file.update(self.mod_ans)
            self.save_file['success'] = True
        else:
            judge_player = DebatePlayer(model_name=self.model_name, name='Judge', temperature=self.temperature, openai_api_key=self.openai_api_key, sleep_time=self.sleep_time, base_url=self.base_url, reasoning_effort=self.reasoning_effort)
            aff_ans = self.affirmative.memory_lst[2]['content']
            neg_ans = self.negative.memory_lst[2]['content']

            judge_player.set_meta_prompt(self.save_file['moderator_meta_prompt'])

            judge_player.add_event(self.save_file['judge_prompt_last1'].replace('##aff_ans##', aff_ans).replace('##neg_ans##', neg_ans))
            ans = judge_player.ask()
            judge_player.add_memory(ans)

            judge_player.add_event(self.save_file['judge_prompt_last2'])
            ans = judge_player.ask()
            judge_player.add_memory(ans)

            ans = eval(ans)
            if ans.get("verdict", '') != '':
                self.save_file['success'] = True
            self.save_file.update(ans)
            self.players.append(judge_player)

        for player in self.players:
            self.save_file['players'][player.name] = player.memory_lst

    def run_sbd(self):
        for round_num in range(self.max_round):
            print(f"===== SBD Phase {round_num + 2} — Symmetric Rebuttal =====\n")

            neg_rebuttals_text = "\n\n".join(self.neg_rebuttals) if self.neg_rebuttals else ""
            aff_rebuttals_text = "\n\n".join(self.aff_rebuttals) if self.aff_rebuttals else ""

            aff_prompt = self.save_file['rebuttal_prompt'] \
                .replace('##oppo_side##', 'Negative side') \
                .replace('##oppo_opening##', self.neg_opening) \
                .replace('##oppo_rebuttals##', neg_rebuttals_text)
            self.affirmative.add_event(aff_prompt)
            aff_rebuttal = self.affirmative.ask()
            self.affirmative.add_memory(aff_rebuttal)
            self.aff_rebuttals.append(aff_rebuttal)

            neg_prompt = self.save_file['rebuttal_prompt'] \
                .replace('##oppo_side##', 'Affirmative side') \
                .replace('##oppo_opening##', self.aff_opening) \
                .replace('##oppo_rebuttals##', aff_rebuttals_text)
            self.negative.add_event(neg_prompt)
            neg_rebuttal = self.negative.ask()
            self.negative.add_memory(neg_rebuttal)
            self.neg_rebuttals.append(neg_rebuttal)

            print(f"===== SBD Moderator Evaluation =====\n")
            aff_all_rebuttals = "\n\n".join(self.aff_rebuttals)
            neg_all_rebuttals = "\n\n".join(self.neg_rebuttals)

            mod_prompt = self.save_file['moderator_eval_prompt'] \
                .replace('##aff_opening##', self.aff_opening) \
                .replace('##neg_opening##', self.neg_opening) \
                .replace('##aff_rebuttals##', aff_all_rebuttals) \
                .replace('##neg_rebuttals##', neg_all_rebuttals)
            self.moderator.add_event(mod_prompt)
            mod_ans = self.moderator.ask()
            self.moderator.add_memory(mod_ans)
            mod_ans = json.loads(mod_ans)

            if mod_ans.get("exhausted", True):
                break

        print(f"===== SBD Final Judgment =====\n")
        judge_player = DebatePlayer(model_name=self.model_name, name='Judge', temperature=self.temperature, openai_api_key=self.openai_api_key, sleep_time=self.sleep_time, base_url=self.base_url, reasoning_effort=self.reasoning_effort)
        judge_player.set_meta_prompt(self.save_file['moderator_meta_prompt'])

        aff_all_rebuttals = "\n\n".join(self.aff_rebuttals)
        neg_all_rebuttals = "\n\n".join(self.neg_rebuttals)

        judge_prompt = self.save_file['judge_final_prompt'] \
            .replace('##aff_opening##', self.aff_opening) \
            .replace('##neg_opening##', self.neg_opening) \
            .replace('##aff_rebuttals##', aff_all_rebuttals) \
            .replace('##neg_rebuttals##', neg_all_rebuttals)
        judge_player.add_event(judge_prompt)
        ans = judge_player.ask()
        judge_player.add_memory(ans)

        ans = json.loads(ans)
        if ans.get("verdict", '') != '':
            self.save_file['success'] = True
        self.save_file.update(ans)
        self.players.append(judge_player)

        for player in self.players:
            self.save_file['players'][player.name] = player.memory_lst


def parse_args():
    parser = argparse.ArgumentParser("", formatter_class=argparse.ArgumentDefaultsHelpFormatter)

    parser.add_argument("-d", "--data-source", type=str, default="test_raid", help="Dataset name for DataLoader")
    parser.add_argument("-o", "--output-root", type=str, default="output", help="Output root directory")
    parser.add_argument("-n", "--max-samples", type=int, default=-1, help="Max samples to process (-1 for all)")
    parser.add_argument("-k", "--api-key", type=str, default=None, help="OpenAI api key (fallback: OPENAI_API_KEY env)")
    parser.add_argument("-m", "--model-name", type=str, default="gpt-5.1", help="Model name")
    parser.add_argument("-t", "--temperature", type=float, default=0, help="Sampling temperature")
    parser.add_argument("-b", "--base-url", type=str, default=None, help="Custom base url (fallback: OPENAI_BASE_URL env)")
    parser.add_argument("--max-round", type=int, default=3, help="Maximum debate rounds")
    parser.add_argument("--reasoning-effort", type=str, default=None, choices=["none", "minimal", "low", "medium", "high"], help="Reasoning effort level (none to disable thinking)")
    parser.add_argument("--sbd", action="store_true", default=False, help="Use Symmetric Blind Debate architecture (eliminates second-mover bias)")
    parser.add_argument("--attack-type", type=str, default=None, help="Attack type for raid_attacks dataset (e.g. homoglyph, paraphrase)")

    return parser.parse_args()


if __name__ == "__main__":
    current_script_path = os.path.abspath(__file__)
    MAD_path = current_script_path.rsplit("/", 2)[0]
    load_dotenv(os.path.join(MAD_path, ".env"))

    args = parse_args()
    openai_api_key = args.api_key or os.environ.get("OPENAI_API_KEY")
    base_url = args.base_url or os.environ.get("OPENAI_BASE_URL")

    # load prompt template and data
    if args.sbd:
        config_name = "config4detect_sbd.json"
    elif os.environ.get("SWAP_STANCE"):
        config_name = "config4detect_swapped.json"
    else:
        config_name = "config4detect.json"
    config = json.load(open(f"{MAD_path}/code/utils/{config_name}", "r"))
    print(f"Using config: {config_name}")

    loader = DataLoader(args.data_source)
    data, n_samples = loader.load(max_samples=args.max_samples, attack_type=args.attack_type)

    all_texts = []
    all_labels = []
    for text in data["original"]:
        all_texts.append(text)
        all_labels.append("human")
    for text in data["sampled"]:
        all_texts.append(text)
        all_labels.append("ai")

    # build output path: <output_root>/<method>/<model>_<dataset>_round<N>/YYYYMMDD_HHMMSS/
    method_name = "sbd" if args.sbd else "mad"
    mode_suffix = "_sbd" if args.sbd else ""
    attack_suffix = f"_{args.attack_type}" if args.attack_type else ""
    param_dir = f"{args.model_name}_{args.data_source}{attack_suffix}{mode_suffix}_round{args.max_round}"
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    save_file_dir = os.path.join(args.output_root, method_name, param_dir, timestamp)
    os.makedirs(save_file_dir, exist_ok=True)
    print(f"Output dir: {save_file_dir}")

    # Save single run config (without per-sample fields)
    run_config = dict(config)
    for key in ('source_text', 'true_label', 'base_verdict'):
        run_config.pop(key, None)
    run_config_path = os.path.join(save_file_dir, "run_config.json")
    with open(run_config_path, 'w') as f:
        json.dump(run_config, f, ensure_ascii=False, indent=4)

    # Create samples subdirectory
    samples_dir = os.path.join(save_file_dir, "samples")
    os.makedirs(samples_dir, exist_ok=True)

    correct = 0
    total = 0
    label_counters = {"human": 0, "ai": 0}
    verdict_counts = {"HUMAN_WRITTEN": 0, "AI_GENERATED": 0, "": 0}
    all_preds = []

    for id, (text, label) in enumerate(tqdm(zip(all_texts, all_labels), total=len(all_texts))):
        # construct prompt for this sample
        sample_config = dict(config)
        sample_config['source_text'] = text
        sample_config['true_label'] = label
        sample_config['base_verdict'] = ""

        # init debate: 
        # a) fill in the template, 
        # b) run baseline analysis for a verdict, 
        # c) create 3 agents and do round-1 debate
        debate = DetectionDebate(model_name=args.model_name, num_players=3, openai_api_key=openai_api_key, prompts=sample_config, temperature=args.temperature, sleep_time=0, base_url=base_url, max_round=args.max_round, reasoning_effort=args.reasoning_effort, sbd_mode=args.sbd)
        
        # if round-1 debate verdict is empty, continue debating until get a verdict, 
        # or reach max round and final judge.
        if args.sbd:
            debate.run_sbd()
        else:
            debate.run()

        # save debate result to json file
        idx = label_counters[label]
        save_path = os.path.join(samples_dir, f"{label}{idx}.json")
        debate.save_file_to_json(save_path)
        label_counters[label] += 1

        # collect verdict and compute running accuracy
        verdict = debate.save_file.get('verdict', '')
        verdict_counts[verdict] = verdict_counts.get(verdict, 0) + 1
        pred = ''
        if verdict == 'AI_GENERATED':
            pred = 'ai'
        elif verdict == 'HUMAN_WRITTEN':
            pred = 'human'
        all_preds.append(pred)
        if pred == label:
            correct += 1
        total += 1
        print(f"[{id}] true={label}, pred={pred}, verdict={verdict}, running acc={correct}/{total}={correct/total:.2%}")

    # Compute metrics (ai = positive class)
    metrics = compute_metrics(all_preds, all_labels, positive='ai')

    # Generate summary report
    report_path = generate_report(metrics, verdict_counts, args, timestamp, save_file_dir)

    print(f"\n===== Final Results =====")
    print(f"Accuracy: {metrics['correct']}/{metrics['total']} = {metrics['accuracy']:.2%}")
    print(f"Report saved to: {report_path}")
