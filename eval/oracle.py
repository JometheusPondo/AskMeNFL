"""
A stand-in language model that answers every eval question with its gold
SQL. Running the eval with it tests everything except the model: name and
season resolution, validation, execution, presentation and the comparison
itself. A case that fails under the oracle is a pipeline or test-set bug.
"""
import json

from eval.cases import Case
from query_engine.llm import LLMReply


class OracleLLM:
    name = "oracle"

    def __init__(self, cases: list[Case]):
        self._gold = {c.question: c for c in cases}

    async def complete_json(self, system: str, user: str, timeout_s: float) -> LLMReply:
        question = user.rsplit("Question: ", 1)[1].split("\n", 1)[0].strip()
        case = self._gold[question]

        if case.match == "error":
            plan = {"status": "decline", "message": "Oracle declines."}
        else:
            plan = {"status": "answer", "sql": case.gold_sql, "chart": None, "answer_template": None}

        return LLMReply(text=json.dumps(plan), model="oracle")
