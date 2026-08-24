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
import re
from dotenv import load_dotenv
from langcodes import Language
from datetime import datetime
from tqdm import tqdm

from dataloader import DataLoader

from utils.agent import Agent, resolve_credentials
from utils.utils import compute_metrics, generate_report
from utils.extract_json import extract_json
from baselines.llm_detector.prompts import THEORY_PROMPTS


NAME_LIST = [
    "Affirmative side",
    "Negative side",
    "Moderator",
]

# Prepended to every audit-SBD meta_prompt when running adversarial-attack
# datasets (RAID attacks): the attack is applied to BOTH human and AI text, so
# the artifact carries no human-vs-AI signal. Models otherwise anchor on it.
ATTACK_PERTURBATION_NOTICE = (
    "ADVERSARIAL-PERTURBATION NOTICE: Some texts here have been deliberately "
    "corrupted with character-level evasion attacks — homoglyph / look-alike "
    "character substitution, zero-width-space insertion, character-level "
    "misspelling, or case manipulation. The SAME attack is applied to human- "
    "and AI-written text alike, so such character artifacts carry NO "
    "information about authorship. Treat them as noise, do NOT cite them as "
    "evidence, and judge the underlying prose. If you see no such character "
    "artifacts in the text, ignore this notice and classify normally.\n\n"
)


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
            sbd_mode: bool = False,
            sbd_v2_mode: bool = False,
            sbd_v2_asym_mode: bool = False,
            audit_sbd_mode: bool = False,
            asym_swap_order: bool = False,
            mod_unified: bool = False,
            audit_no_defender: bool = False,
            attack_type: str = None,
            judge_model_name: str = None,
            auditor_model_name: str = None,
            cd_rounds: int = 1,
            init_judge_plain: bool = False
        ) -> None:
        self.model_name = model_name
        self.judge_model_name = judge_model_name or model_name
        self.auditor_model_name = auditor_model_name or model_name
        self.cd_rounds = cd_rounds
        self.temperature = temperature
        self.num_players = num_players
        self.openai_api_key = openai_api_key
        self.max_round = max_round
        self.sleep_time = sleep_time
        self.base_url = base_url
        self.reasoning_effort = reasoning_effort
        self.sbd_mode = sbd_mode
        self.sbd_v2_mode = sbd_v2_mode
        self.sbd_v2_asym_mode = sbd_v2_asym_mode
        self.audit_sbd_mode = audit_sbd_mode
        self.asym_swap_order = asym_swap_order
        self.mod_unified = mod_unified
        self.audit_no_defender = audit_no_defender
        self.attack_type = attack_type
        self.init_judge_plain = init_judge_plain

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
        if self.audit_sbd_mode:
            self.init_agents_audit_sbd()
        elif self.sbd_v2_asym_mode or self.sbd_v2_mode:
            self.creat_agents()
            self.init_agents_sbd_v2()
        elif self.sbd_mode:
            self.creat_agents()
            self.init_agents_sbd()
        else:
            self.creat_agents()
            self.init_agents()

    def init_prompt(self):
        def prompt_replace(key):
            if key in self.save_file and isinstance(self.save_file[key], str):
                self.save_file[key] = self.save_file[key].replace("##source_text##", self.save_file["source_text"])

        prompt_replace("base_prompt")
        if self.audit_sbd_mode:
            prompt_replace("initial_meta_prompt")
            prompt_replace("initial_prompt")
            prompt_replace("challenger_meta_prompt")
            prompt_replace("challenger_prompt")
            prompt_replace("defender_meta_prompt")
            prompt_replace("defender_prompt")
            prompt_replace("auditor_meta_prompt")
            prompt_replace("auditor_prompt")
            prompt_replace("challenger_prompt_r2")
            prompt_replace("defender_prompt_r2")
            prompt_replace("auditor_prompt_r2")
            prompt_replace("auditor_prompt_no_defender_r2")
            if self.attack_type:
                for key in ("initial_meta_prompt", "challenger_meta_prompt",
                            "defender_meta_prompt", "auditor_meta_prompt"):
                    if key in self.save_file and isinstance(self.save_file[key], str):
                        self.save_file[key] = ATTACK_PERTURBATION_NOTICE + self.save_file[key]
            return
        prompt_replace("player_meta_prompt")
        prompt_replace("moderator_meta_prompt")
        if self.sbd_v2_mode or self.sbd_v2_asym_mode:
            prompt_replace("aff_opening_prompt")
            prompt_replace("neg_opening_prompt")
            prompt_replace("judge_meta_prompt")
        elif self.sbd_mode:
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

    def init_agents_audit_sbd(self):
        """Create audit-SBD agents without starting the pipeline."""
        names = ["Initial Judge", "Challenger", "Auditor"] if self.audit_no_defender \
            else ["Initial Judge", "Challenger", "Defender", "Auditor"]
        role_models = {
            "Initial Judge": self.judge_model_name,
            "Challenger":    self.model_name,
            "Defender":      self.model_name,
            "Auditor":       self.auditor_model_name,
        }
        self.players = [
            DebatePlayer(
                model_name=role_models[name],
                name=name,
                temperature=self.temperature,
                openai_api_key=self.openai_api_key,
                sleep_time=self.sleep_time,
                base_url=self.base_url,
                reasoning_effort=self.reasoning_effort,
            )
            for name in names
        ]
        self.initial_judge = self.players[0]
        self.challenger = self.players[1]
        if self.audit_no_defender:
            self.auditor = self.players[2]
        else:
            self.defender = self.players[2]
            self.auditor = self.players[3]

        if not self.init_judge_plain:
            self.initial_judge.set_meta_prompt(self.save_file["initial_meta_prompt"])
        self.challenger.set_meta_prompt(self.save_file["challenger_meta_prompt"])
        if not self.audit_no_defender:
            self.defender.set_meta_prompt(self.save_file["defender_meta_prompt"])
        self.auditor.set_meta_prompt(self.save_file["auditor_meta_prompt"])

    def init_agents_sbd(self):
        self.affirmative.set_meta_prompt(self.save_file['player_meta_prompt'])
        self.negative.set_meta_prompt(self.save_file['player_meta_prompt'])

        print(f"===== SBD Phase 1 — Opening =====\n")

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
        # Per-agent API token usage (prompt/completion/total); captures the
        # hidden reasoning tokens that the saved text omits.
        self.save_file['usage'] = {ag.name: ag.total_usage for ag in self.players}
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
        print(f"===== SBD Phase 2 — Symmetric Rebuttal =====\n")

        aff_prompt = self.save_file['rebuttal_prompt'] \
            .replace('##my_side##', 'Affirmative side') \
            .replace('##oppo_side##', 'Negative side') \
            .replace('##oppo_opening##', self.neg_opening) \
            .replace('##oppo_rebuttals##', '')
        self.affirmative.add_event(aff_prompt)
        aff_rebuttal = self.affirmative.ask()
        self.affirmative.add_memory(aff_rebuttal)
        self.aff_rebuttals.append(aff_rebuttal)

        neg_prompt = self.save_file['rebuttal_prompt'] \
            .replace('##my_side##', 'Negative side') \
            .replace('##oppo_side##', 'Affirmative side') \
            .replace('##oppo_opening##', self.aff_opening) \
            .replace('##oppo_rebuttals##', '')
        self.negative.add_event(neg_prompt)
        neg_rebuttal = self.negative.ask()
        self.negative.add_memory(neg_rebuttal)
        self.neg_rebuttals.append(neg_rebuttal)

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

    def _audit_initial_judge(self):
        """Run the initial single-model judgment."""
        print(f"===== Audit-SBD Initial Judge =====\n")

        # init_judge_plain: match LLM-judge baseline (theory="none") — single user prompt, no system message.
        if self.init_judge_plain:
            init_prompt = THEORY_PROMPTS["none"].format(text=self.save_file["source_text"])
            if self.attack_type:
                init_prompt = ATTACK_PERTURBATION_NOTICE + init_prompt
        else:
            init_prompt = self.save_file["initial_prompt"]
        self.initial_judge.add_event(init_prompt)
        response = self.initial_judge.ask()
        self.initial_judge.add_memory(response)

        result = extract_json(response)
        if result is None:
            print("[WARN] Initial Judge JSON parsing failed")
            result = {"verdict": "", "confidence": 0.0, "analysis": "parse_error"}

        self.save_file["initial_verdict"] = result.get("verdict", "")
        self.save_file["initial_confidence"] = result.get("confidence", 0.0)
        initial_analysis = result.get("analysis", result.get("reasoning", ""))
        if isinstance(initial_analysis, list):
            initial_analysis = " | ".join(str(x) for x in initial_analysis)
        self.save_file["initial_reasoning"] = initial_analysis
        result["analysis"] = initial_analysis
        return result

    def _audit_challenge(self, initial_result, round_num=1, prev_defense_result=None):
        """Ask the challenger to audit the initial judgment."""
        print(f"===== Audit-SBD Challenger (Round {round_num}) =====\n")

        template_key = "challenger_prompt" if round_num == 1 else "challenger_prompt_r2"
        prompt = self.save_file[template_key] \
            .replace("##initial_verdict##", initial_result.get("verdict", "")) \
            .replace("##initial_confidence##", str(initial_result.get("confidence", 0.0))) \
            .replace("##initial_reasoning##", initial_result.get("analysis", initial_result.get("reasoning", "")))
        if prev_defense_result:
            prompt = prompt \
                .replace("##defense##", prev_defense_result.get("defense", "")) \
                .replace("##defender_qualified##", str(prev_defense_result.get("qualified", False))) \
                .replace("##defender_revised_verdict##", prev_defense_result.get("revised_verdict") or "")
        self.challenger.add_event(prompt)
        response = self.challenger.ask()
        self.challenger.add_memory(response)

        result = extract_json(response)
        if result is None:
            print("[WARN] Challenger JSON parsing failed")
            result = {"challenge": "parse_error", "target_verdict": "", "confidence": 0.0}

        self.save_file["challenge"] = result.get("challenge", "")
        self.save_file["challenge_target_verdict"] = result.get("target_verdict", "")
        return result

    def _audit_defend(self, initial_result, challenge_result, round_num=1):
        """Ask the defender to respond to the challenge."""
        print(f"===== Audit-SBD Defender (Round {round_num}) =====\n")

        template_key = "defender_prompt" if round_num == 1 else "defender_prompt_r2"
        prompt = self.save_file[template_key] \
            .replace("##initial_verdict##", initial_result.get("verdict", "")) \
            .replace("##initial_confidence##", str(initial_result.get("confidence", 0.0))) \
            .replace("##initial_reasoning##", initial_result.get("analysis", initial_result.get("reasoning", ""))) \
            .replace("##challenge##", challenge_result.get("challenge", "")) \
            .replace("##challenge_target_verdict##", challenge_result.get("target_verdict", "")) \
            .replace("##challenge_confidence##", str(challenge_result.get("confidence", 0.0)))
        self.defender.add_event(prompt)
        response = self.defender.ask()
        self.defender.add_memory(response)

        result = extract_json(response)
        if result is None:
            print("[WARN] Defender JSON parsing failed")
            result = {"defense": "parse_error", "qualified": False, "revised_verdict": initial_result.get("verdict", ""), "confidence": 0.0}

        self.save_file["defense"] = result.get("defense", "")
        self.save_file["defender_qualified"] = result.get("qualified", False)
        self.save_file["defense_confidence"] = result.get("confidence", 0.0)
        return result

    def _audit_final(self, initial_result, challenge_result, defense_result, rounds_history=None):
        """Run the final auditor decision."""
        print(f"===== Audit-SBD Auditor Final Verdict =====\n")

        if self.cd_rounds > 1 and rounds_history:
            template_key = "auditor_prompt_no_defender_r2" if self.audit_no_defender else "auditor_prompt_r2"
            prompt = self.save_file[template_key] \
                .replace("##initial_verdict##", initial_result.get("verdict", "")) \
                .replace("##initial_confidence##", str(initial_result.get("confidence", 0.0))) \
                .replace("##initial_reasoning##", initial_result.get("analysis", initial_result.get("reasoning", ""))) \
                .replace("##rounds_history##", rounds_history)
        else:
            template_key = "auditor_prompt_no_defender" if self.audit_no_defender else "auditor_prompt"
            d = defense_result or {}
            prompt = self.save_file[template_key] \
                .replace("##initial_verdict##", initial_result.get("verdict", "")) \
                .replace("##initial_confidence##", str(initial_result.get("confidence", 0.0))) \
                .replace("##initial_reasoning##", initial_result.get("analysis", initial_result.get("reasoning", ""))) \
                .replace("##challenge##", challenge_result.get("challenge", "")) \
                .replace("##challenge_target_verdict##", challenge_result.get("target_verdict", "")) \
                .replace("##challenge_confidence##", str(challenge_result.get("confidence", 0.0))) \
                .replace("##defense##", d.get("defense", "")) \
                .replace("##defender_qualified##", str(d.get("qualified", False))) \
                .replace("##defender_revised_verdict##", d.get("revised_verdict") or "") \
                .replace("##defense_confidence##", str(d.get("confidence", 0.0)))
        self.auditor.add_event(prompt)
        response = self.auditor.ask()
        self.auditor.add_memory(response)

        result = extract_json(response)
        if result is None:
            print("[WARN] Auditor JSON parsing failed")
            result = {
                "accept_initial": True,
                "verdict": initial_result.get("verdict") or "",
                "confidence": initial_result.get("confidence", 0.0),
                "reason": "parse_error; fallback_to_initial",
            }

        self.save_file["accept_initial"] = result.get("accept_initial", False)
        self.save_file["verdict"] = result.get("verdict") or ""
        self.save_file["confidence"] = result.get("confidence", 0.0)
        self.save_file["Reason"] = result.get("reason", "")
        self.save_file["audit_reason"] = result.get("reason", "")
        if self.save_file["verdict"]:
            self.save_file["success"] = True
        return result

    def _format_cd_round(self, round_num, challenge_result, defense_result):
        parts = [f"Round {round_num}:"]
        parts.append("Challenger:")
        parts.append(f"- target_verdict: {challenge_result.get('target_verdict', '')}")
        parts.append(f"- confidence: {challenge_result.get('confidence', 0.0)}")
        parts.append(f"- challenge: {challenge_result.get('challenge', '')}")
        if defense_result:
            parts.append("Defender:")
            parts.append(f"- qualified: {defense_result.get('qualified', False)}")
            parts.append(f"- revised_verdict: {defense_result.get('revised_verdict', '')}")
            parts.append(f"- confidence: {defense_result.get('confidence', 0.0)}")
            parts.append(f"- defense: {defense_result.get('defense', '')}")
        return "\n".join(parts)

    def run_audit_sbd(self):
        """Run audit-SBD challenge/defense/audit cycle(s)."""
        initial_result = self._audit_initial_judge()

        if self.cd_rounds == 1:
            challenge_result = self._audit_challenge(initial_result)
            defense_result = None if self.audit_no_defender else self._audit_defend(initial_result, challenge_result)
            self._audit_final(initial_result, challenge_result, defense_result)
        else:
            defense_result = None
            rounds_history_parts = []
            for i in range(self.cd_rounds):
                challenge_result = self._audit_challenge(
                    initial_result, round_num=i+1, prev_defense_result=defense_result)
                if not self.audit_no_defender:
                    defense_result = self._audit_defend(
                        initial_result, challenge_result, round_num=i+1)
                rounds_history_parts.append(
                    self._format_cd_round(i+1, challenge_result, defense_result))
            rounds_history = "\n\n".join(rounds_history_parts)
            self._audit_final(initial_result, challenge_result, defense_result,
                              rounds_history=rounds_history)
            self.save_file["rounds_history"] = rounds_history

        self.save_file["stages_completed"] = f"audit_round{self.cd_rounds}"
        self.save_file["cd_rounds"] = self.cd_rounds
        self._save_players()

    def init_agents_sbd_v2(self):
        """Stage 1: Opening — symmetric, both sides see only source_text."""
        self.affirmative.set_meta_prompt(self.save_file['player_meta_prompt'])
        self.negative.set_meta_prompt(self.save_file['player_meta_prompt'])
        self.moderator.set_meta_prompt(self.save_file['moderator_meta_prompt'])

        print(f"===== SBD-v2 Stage 1 — Opening =====\n")

        self.affirmative.add_event(self.save_file['aff_opening_prompt'])
        self.aff_opening = self.affirmative.ask()
        self.affirmative.add_memory(self.aff_opening)

        self.negative.add_event(self.save_file['neg_opening_prompt'])
        self.neg_opening = self.negative.ask()
        self.negative.add_memory(self.neg_opening)

        self.stage_history = [
            {"stage_name": "opening", "aff_text": self.aff_opening, "neg_text": self.neg_opening}
        ]

    def _build_debate_history(self):
        """Assemble debate history string from all completed stages."""
        parts = []
        for entry in self.stage_history:
            stage = entry["stage_name"]
            parts.append(
                f"Affirmative side (argues AI-generated) {stage}:\n\"\"\"{entry['aff_text']}\"\"\"\n\n"
                f"Negative side (argues human-written) {stage}:\n\"\"\"{entry['neg_text']}\"\"\""
            )
        return "\n\n".join(parts)

    def _run_symmetric_stage(self, stage_name: str):
        """Run one symmetric stage. Both sides see only prior completed stages."""
        print(f"===== SBD-v2 Stage: {stage_name.capitalize()} =====\n")

        debate_history = self._build_debate_history()
        stage_instruction = self.save_file[f"stage_instruction_{stage_name}"]

        aff_prompt = self.save_file['stage_prompt'] \
            .replace('##my_side##', 'Affirmative side (argues AI-generated)') \
            .replace('##debate_history##', debate_history) \
            .replace('##stage_name##', stage_name) \
            .replace('##stage_instruction##', stage_instruction)
        self.affirmative.add_event(aff_prompt)
        aff_response = self.affirmative.ask()
        self.affirmative.add_memory(aff_response)

        neg_prompt = self.save_file['stage_prompt'] \
            .replace('##my_side##', 'Negative side (argues human-written)') \
            .replace('##debate_history##', debate_history) \
            .replace('##stage_name##', stage_name) \
            .replace('##stage_instruction##', stage_instruction)
        self.negative.add_event(neg_prompt)
        neg_response = self.negative.ask()
        self.negative.add_memory(neg_response)

        self.stage_history.append({
            "stage_name": stage_name,
            "aff_text": aff_response,
            "neg_text": neg_response
        })

    STAGE_GUIDANCE = {
        "Opening": (
            "Only the opening statements have been presented. "
            "Judge as sufficient if one side presents clearly stronger and more convincing arguments."
        ),
    }

    def _moderator_check(self, current_stage=""):
        """Moderator evaluates sufficiency. Returns parsed dict."""
        print(f"===== SBD-v2 Moderator Sufficiency Check (after {current_stage}) =====\n")

        debate_history = self._build_debate_history()

        stage_guidance = self.STAGE_GUIDANCE.get(current_stage, "")
        mod_prompt = self.save_file['moderator_sufficiency_prompt'] \
            .replace('##debate_history##', debate_history) \
            .replace('##current_stage##', current_stage) \
            .replace('##stage_guidance##', stage_guidance)
        self.moderator.add_event(mod_prompt)
        mod_response = self.moderator.ask()
        self.moderator.add_memory(mod_response)

        result = extract_json(mod_response)
        if result is None:
            print(f"[WARN] Moderator JSON parsing failed, continuing to next stage")
            return {"sufficient": False, "verdict": "", "reason": "parse_error"}

        return result

    def _moderator_analyze(self, verdict):
        """Moderator provides comprehensive analysis for a given verdict."""
        print(f"===== SBD-v2 Moderator Analysis =====\n")

        debate_history = self._build_debate_history()

        mod_prompt = self.save_file['moderator_analysis_prompt'] \
            .replace('##verdict##', verdict) \
            .replace('##debate_history##', debate_history)
        self.moderator.add_event(mod_prompt)
        mod_response = self.moderator.ask()
        self.moderator.add_memory(mod_response)

        result = extract_json(mod_response)
        if result is None:
            return ""

        return result.get("analysis", "")

    def _judge_final(self):
        """Judge reviews debate history and gives final verdict."""
        print(f"===== SBD-v2 Judge Final Verdict =====\n")
        judge_player = DebatePlayer(
            model_name=self.model_name, name='Judge',
            temperature=self.temperature,
            openai_api_key=self.openai_api_key,
            sleep_time=self.sleep_time,
            base_url=self.base_url,
            reasoning_effort=self.reasoning_effort
        )
        judge_player.set_meta_prompt(self.save_file['judge_meta_prompt'])

        debate_history = self._build_debate_history()
        judge_prompt = self.save_file['judge_final_prompt'] \
            .replace('##debate_history##', debate_history)
        judge_player.add_event(judge_prompt)
        ans = judge_player.ask()
        judge_player.add_memory(ans)

        ans = extract_json(ans)
        if ans is not None and ans.get("verdict", ""):
            self.save_file['success'] = True
            self.save_file.update(ans)
        self.players.append(judge_player)

    def _save_players(self):
        """Save all players' memory to save_file."""
        for player in self.players:
            self.save_file['players'][player.name] = player.memory_lst

    def _run_asymmetric_stage(self, stage_name: str):
        """Run one asymmetric stage. Second speaker sees first speaker's current-round response.

        Default order: Aff speaks first, Neg responds.
        If self.asym_swap_order: Neg speaks first, Aff responds.
        """
        print(f"===== SBD-v2 Asymmetric Stage: {stage_name.capitalize()} =====\n")

        debate_history = self._build_debate_history()
        stage_instruction = self.save_file[f"stage_instruction_{stage_name}"]

        if not self.asym_swap_order:
            first_player, first_label = self.affirmative, "Affirmative side (argues AI-generated)"
            second_player, second_label = self.negative, "Negative side (argues human-written)"
            first_key, second_key = "aff_text", "neg_text"
        else:
            first_player, first_label = self.negative, "Negative side (argues human-written)"
            second_player, second_label = self.affirmative, "Affirmative side (argues AI-generated)"
            first_key, second_key = "neg_text", "aff_text"

        # First speaker: sees only completed debate_history (same as symmetric)
        first_prompt = self.save_file['stage_prompt'] \
            .replace('##my_side##', first_label) \
            .replace('##debate_history##', debate_history) \
            .replace('##stage_name##', stage_name) \
            .replace('##stage_instruction##', stage_instruction)
        first_player.add_event(first_prompt)
        first_response = first_player.ask()
        first_player.add_memory(first_response)

        # Second speaker: sees debate_history + first speaker's current response
        opponent_current = (
            f"{first_label} {stage_name} (just delivered):\n"
            f"\"\"\"{first_response}\"\"\""
        )
        second_prompt = self.save_file['stage_prompt_asym'] \
            .replace('##my_side##', second_label) \
            .replace('##debate_history##', debate_history) \
            .replace('##stage_name##', stage_name) \
            .replace('##stage_instruction##', stage_instruction) \
            .replace('##opponent_current_response##', opponent_current)
        second_player.add_event(second_prompt)
        second_response = second_player.ask()
        second_player.add_memory(second_response)

        # Append completed stage — keys always map aff_text→Aff, neg_text→Neg
        stage_entry = {"stage_name": stage_name}
        stage_entry[first_key] = first_response
        stage_entry[second_key] = second_response
        self.stage_history.append(stage_entry)

    def run_sbd_v2_asym(self):
        """3-stage asymmetric debate with Opening-only moderator check.

        Pipeline:
          Opening -> Moderator(sufficient?)
            Yes (split) -> Judge (final verdict)
            Yes (unified) -> use Moderator verdict directly
            No  -> Rebuttal -> Free -> Judge (final verdict)
        """
        # Check after opening
        mod_result = self._moderator_check(current_stage="Opening")
        if mod_result.get("sufficient", False):
            if self.mod_unified:
                print(f"===== SBD-v2-Asym: Moderator sufficient (unified), using mod verdict =====\n")
                self.save_file['success'] = True
                self.save_file['verdict'] = mod_result['verdict']
                self.save_file['confidence'] = mod_result.get('confidence', 0.0)
                self.save_file['Reason'] = mod_result.get('reason', '')
                self.save_file['stages_completed'] = 1
                self._save_players()
                return
            print(f"===== SBD-v2-Asym: Moderator sufficient after Opening, skip to Judge =====\n")
            self.save_file['stages_completed'] = 1
            self._judge_final()
            self._save_players()
            return

        # Rebuttal + Free (asymmetric), then Judge
        for stage_name in ["rebuttal", "free"]:
            self._run_asymmetric_stage(stage_name)

        self.save_file['stages_completed'] = 3
        self._judge_final()
        self._save_players()

    def run_sbd_v2(self):
        """3-stage symmetric debate with Opening-only moderator check.

        Pipeline:
          Opening -> Moderator(sufficient?)
            Yes (split) -> Judge (final verdict)
            Yes (unified) -> use Moderator verdict directly
            No  -> Rebuttal -> Free -> Judge (final verdict)
        """
        # Check after opening
        mod_result = self._moderator_check(current_stage="Opening")
        if mod_result.get("sufficient", False):
            if self.mod_unified:
                print(f"===== SBD-v2: Moderator sufficient (unified), using mod verdict =====\n")
                self.save_file['success'] = True
                self.save_file['verdict'] = mod_result['verdict']
                self.save_file['confidence'] = mod_result.get('confidence', 0.0)
                self.save_file['Reason'] = mod_result.get('reason', '')
                self.save_file['stages_completed'] = 1
                self._save_players()
                return
            print(f"===== SBD-v2: Moderator sufficient after Opening, skip to Judge =====\n")
            self.save_file['stages_completed'] = 1
            self._judge_final()
            self._save_players()
            return

        # Rebuttal + Free, then Judge
        for stage_name in ["rebuttal", "free"]:
            self._run_symmetric_stage(stage_name)

        self.save_file['stages_completed'] = 3
        self._judge_final()
        self._save_players()


def parse_args():
    parser = argparse.ArgumentParser("", formatter_class=argparse.ArgumentDefaultsHelpFormatter)

    parser.add_argument("-d", "--data-source", type=str, default="test_raid",
                        help="Dataset name for DataLoader, e.g. test_raid/test_m4/test_detectrl_multillm/test_realdet/test_evobench/test_cred/test_hart/test_apt/test_imbd (test_raid_attacks needs --attack-type)")
    parser.add_argument("-o", "--output-root", type=str, default="output", help="Output root directory")
    parser.add_argument("-n", "--max-samples", type=int, default=-1, help="Max samples to process (-1 for all)")
    parser.add_argument("-k", "--api-key", type=str, default=None, help="OpenAI api key (fallback: OPENAI_API_KEY env)")
    parser.add_argument("-m", "--model-name", type=str, default="gpt-5.1", help="Model name")
    parser.add_argument("-t", "--temperature", type=float, default=0, help="Sampling temperature")
    parser.add_argument("-b", "--base-url", type=str, default=None, help="Custom base url (fallback: OPENAI_BASE_URL env)")
    parser.add_argument("--max-round", type=int, default=3, help="Maximum debate rounds")
    parser.add_argument("--reasoning-effort", type=str, default=None, choices=["none", "minimal", "low", "medium", "high"], help="Reasoning effort level (none to disable thinking)")
    parser.add_argument("--sbd", action="store_true", default=False, help="Use Symmetric Debate architecture (eliminates second-mover bias)")
    parser.add_argument("--sbd-v2", action="store_true", default=False, help="Use 4-stage symmetric debate with dynamic early termination")
    parser.add_argument("--sbd-v2-asym", action="store_true", default=False, help="Use 4-stage asymmetric debate (second speaker sees first speaker's current response)")
    parser.add_argument("--audit-sbd", action="store_true", default=False, help="Use Audit-SBD architecture with initial judgment plus adversarial audit")
    parser.add_argument("--asym-swap", action="store_true", default=False, help="In asymmetric mode, reverse speaking order (Neg first, Aff responds)")
    parser.add_argument("--attack-type", type=str, default=None, help="Attack type for raid_attacks dataset (e.g. homoglyph, paraphrase)")
    parser.add_argument("--mod-unified", action="store_true", default=False, help="Unified moderator: returns verdict directly when sufficient (no Judge)")
    parser.add_argument("--audit-no-defender", action="store_true", default=False, help="Audit-SBD ablation: skip Defender stage (Initial Judge -> Challenger -> Auditor)")
    parser.add_argument("--judge-model", type=str, default=None, help="Model for Initial Judge in Audit-SBD (default: same as --model-name)")
    parser.add_argument("--auditor-model", type=str, default=None, help="Model for Auditor in Audit-SBD (default: same as --model-name)")
    parser.add_argument("--cd-rounds", type=int, default=1, help="Number of challenge-defend rounds in Audit-SBD (default: 1)")
    parser.add_argument("--init-judge-plain", action="store_true", default=False, help="Audit-SBD Initial Judge uses the LLM-judge baseline prompt (theory='none': single user prompt, no system meta_prompt)")
    parser.add_argument("--theory", type=str, default="none",
                        choices=["none", "polished"],
                        help="Detection prompt variant (currently only audit-sbd honors 'polished')")
    parser.add_argument("--sample-label", type=str, default="both",
                        choices=["human", "ai", "both"],
                        help="Run only human samples, only ai samples, or both")
    parser.add_argument("--sample-ids", type=str, default=None,
                        help="Comma/space-separated subset to run, e.g. 'ai1,ai26,human3'. "
                             "Each id is <label><orig-index>, matching the numeric suffix of the "
                             "full-run output file. When set it OVERRIDES --max-samples (forces a "
                             "full load so the ids exist) and --sample-label (runs exactly the "
                             "listed ids regardless of label).")

    return parser.parse_args()


def parse_sample_ids(raw):
    """Parse 'ai1, ai26,human3' -> set of (label, idx); None when not provided."""
    if not raw:
        return None
    wanted = set()
    for tok in re.split(r"[,\s]+", raw.strip()):
        if not tok:
            continue
        m = re.match(r"^(human|ai)(\d+)$", tok)
        if not m:
            print(f"[WARN] ignoring malformed --sample-ids token: {tok!r}")
            continue
        wanted.add((m.group(1), int(m.group(2))))
    return wanted or None


if __name__ == "__main__":
    current_script_path = os.path.abspath(__file__)
    MAD_path = current_script_path.rsplit("/", 2)[0]
    load_dotenv(os.path.join(MAD_path, ".env"))

    args = parse_args()
    openai_api_key, base_url = resolve_credentials(args.model_name, args.api_key, args.base_url)

    # load prompt template and data
    if args.audit_sbd:
        config_name = "config4detect_audit_sbd_polished.json" if args.theory == "polished" else "config4detect_audit_sbd.json"
    elif args.sbd_v2_asym:
        config_name = "config4detect_sbd_v2_asym.json"
    elif args.sbd_v2:
        config_name = "config4detect_sbd_v2.json"
    elif args.sbd:
        config_name = "config4detect_sbd.json"
    elif os.environ.get("SWAP_STANCE"):
        config_name = "config4detect_swapped.json"
    else:
        config_name = "config4detect.json"
    config = json.load(open(f"{MAD_path}/code/utils/{config_name}", "r"))
    print(f"Using config: {config_name}")

    # --sample-ids (if set) overrides both --max-samples and --sample-label:
    #   - force a full load (max_samples=-1) so the requested ids are present;
    #   - ignore --sample-label so any listed id runs regardless of its label.
    load_max = -1 if args.sample_ids else args.max_samples
    loader = DataLoader(args.data_source)
    data, n_samples = loader.load(max_samples=load_max, attack_type=args.attack_type)

    # orig_idx is the position within that label's data list, i.e. the numeric suffix
    # of the full-run output file (e.g. ai104), so subset runs line up 1:1 with full runs.
    wanted = parse_sample_ids(args.sample_ids)
    all_texts, all_labels, all_ids = [], [], []
    for label, key in (("human", "original"), ("ai", "sampled")):
        if wanted is None and args.sample_label not in ("both", label):
            continue
        for orig_idx, text in enumerate(data[key]):
            if wanted is not None and (label, orig_idx) not in wanted:
                continue
            all_texts.append(text)
            all_labels.append(label)
            all_ids.append(orig_idx)

    # warn about ids absent from the loaded data (e.g. out-of-range index)
    if wanted is not None:
        matched = set(zip(all_labels, all_ids))
        missing = sorted(wanted - matched)
        if missing:
            print("[WARN] --sample-ids not found (skipped): "
                  + ", ".join(f"{lbl}{i}" for lbl, i in missing))

    # build output path: <output_root>/<method>/<model>_<dataset>_round<N>/YYYYMMDD_HHMMSS/
    if args.audit_sbd:
        method_name = "audit_sbd"
        mode_suffix = "_audit_sbd_no_defender" if args.audit_no_defender else "_audit_sbd"
        round_value = args.cd_rounds
    elif args.sbd_v2_asym:
        method_name = "sbd_v2_asym"
        mode_suffix = "_sbd_v2_asym"
        round_value = args.max_round
    elif args.sbd_v2:
        method_name = "sbd_v2"
        mode_suffix = "_sbd_v2"
        round_value = args.max_round
    elif args.sbd:
        method_name = "sbd"
        mode_suffix = "_sbd"
        round_value = args.max_round
    else:
        method_name = "mad"
        mode_suffix = ""
        round_value = args.max_round
    attack_suffix = f"_{args.attack_type}" if args.attack_type else ""
    label_suffix = "" if args.sample_label == "both" else f"_{args.sample_label}-only"
    theory_suffix = f"_{args.theory}" if (args.audit_sbd and args.theory != "none") else ""
    role_suffix = ""
    if args.audit_sbd:
        role_parts = []
        if args.judge_model:
            role_parts.append(f"j={args.judge_model}")
        if args.auditor_model:
            role_parts.append(f"a={args.auditor_model}")
        if role_parts:
            role_suffix = "_" + "_".join(role_parts)
    model_name_safe = args.model_name.replace("/", "_")
    param_dir = f"{model_name_safe}_{args.data_source}{attack_suffix}{mode_suffix}{theory_suffix}{role_suffix}_round{round_value}{label_suffix}"
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    save_file_dir = os.path.join(args.output_root, method_name, param_dir, timestamp)
    os.makedirs(save_file_dir, exist_ok=True)
    print(f"Output dir: {save_file_dir}")

    # Save single run config (without per-sample fields)
    run_config = dict(config)
    for key in ('source_text', 'true_label', 'base_verdict'):
        run_config.pop(key, None)
    run_config['model_name'] = args.model_name
    run_config['judge_model_name'] = args.judge_model
    run_config['auditor_model_name'] = args.auditor_model
    run_config['cd_rounds'] = args.cd_rounds
    run_config['init_judge_plain'] = args.init_judge_plain
    run_config_path = os.path.join(save_file_dir, "run_config.json")
    with open(run_config_path, 'w') as f:
        json.dump(run_config, f, ensure_ascii=False, indent=4)

    # Create samples subdirectory
    samples_dir = os.path.join(save_file_dir, "samples")
    os.makedirs(samples_dir, exist_ok=True)

    correct = 0
    total = 0
    verdict_counts = {"HUMAN_WRITTEN": 0, "AI_GENERATED": 0, "": 0}
    all_preds = []

    for id, (text, label, orig_idx) in enumerate(tqdm(zip(all_texts, all_labels, all_ids), total=len(all_texts))):
        # construct prompt for this sample
        sample_config = dict(config)
        sample_config['source_text'] = text
        sample_config['true_label'] = label
        sample_config['base_verdict'] = ""

        # init debate:
        # a) fill in the template,
        # b) run baseline analysis for a verdict,
        # c) create 3 agents and do round-1 debate
        # NOTE: wrap per-sample init+run so one failure (e.g. transient API error)
        # does not abort the whole dataset; the failed sample is recorded and skipped.
        try:
            debate = DetectionDebate(model_name=args.model_name, num_players=3, openai_api_key=openai_api_key, prompts=sample_config, temperature=args.temperature, sleep_time=0, base_url=base_url, max_round=args.max_round, reasoning_effort=args.reasoning_effort, sbd_mode=args.sbd, sbd_v2_mode=args.sbd_v2, sbd_v2_asym_mode=args.sbd_v2_asym, audit_sbd_mode=args.audit_sbd, asym_swap_order=args.asym_swap, mod_unified=args.mod_unified, audit_no_defender=args.audit_no_defender, attack_type=args.attack_type, judge_model_name=args.judge_model, auditor_model_name=args.auditor_model, cd_rounds=args.cd_rounds, init_judge_plain=args.init_judge_plain)

            if args.audit_sbd:
                debate.run_audit_sbd()
            elif args.sbd_v2_asym:
                debate.run_sbd_v2_asym()
            elif args.sbd_v2:
                debate.run_sbd_v2()
            elif args.sbd:
                debate.run_sbd()
            else:
                debate.run()
        except Exception as e:
            import traceback
            tb = traceback.format_exc()
            print(f"[ERROR] sample {label}{orig_idx} (batch id={id}) failed, skipping:\n{tb}")
            err_path = os.path.join(samples_dir, f"{label}{orig_idx}.json")
            with open(err_path, 'w') as ef:
                json.dump({'source_text': text, 'true_label': label, 'verdict': '', 'success': False, 'error': str(e), 'traceback': tb}, ef, ensure_ascii=False, indent=4)
            verdict_counts[''] = verdict_counts.get('', 0) + 1
            all_preds.append('')
            total += 1
            continue

        # save debate result to json file
        save_path = os.path.join(samples_dir, f"{label}{orig_idx}.json")
        debate.save_file_to_json(save_path)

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
