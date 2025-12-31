"""
Example output guardrail for conference extraction.
This file contains minimal stubs so it's runnable as an example. Replace
stubs with your project's actual Agent/Runner/context types.
"""
import json
from dataclasses import dataclass
from typing import Any, Dict, List


# --- Minimal stubs to make the example runnable ---
@dataclass
class Agent:
    name: str
    instructions: str
    output_type: Any = None

@dataclass
class MessageOutput:
    response: str

@dataclass
class RunResult:
    final_output: MessageOutput
    validity: Dict[str, bool] = None

class Runner:
    @staticmethod
    async def run(agent: Agent, prompt: str, context: Any = None) -> RunResult:
        """Fake runner: apply simple validation rules over JSON text in prompt.
        The guardrail agent would normally be an LLM that checks the content.
        """
        try:
            payload = json.loads(prompt)
        except Exception:
            return RunResult(final_output=MessageOutput(response=prompt), validity={"json": False})

        # Basic validations
        checks = {
            "title": bool(payload.get("title")),
            "url": bool(payload.get("url")),
            "year": isinstance(payload.get("year"), int),
            "start_date": bool(payload.get("start_date")),
            "end_date": bool(payload.get("end_date")),
            "topics": isinstance(payload.get("topics"), list),
        }

        return RunResult(final_output=MessageOutput(response=json.dumps({"validations": checks})), validity=checks)


# Guardrail types and decorator stub
@dataclass
class GuardrailFunctionOutput:
    output_info: MessageOutput
    tripwire_triggered: bool

def output_guardrail(func):
    """Decorator stub that would register the guardrail in a real system.
    Here it's a no-op.
    """
    return func


# --- Conference-specific guardrail agent ---
class ConferenceProceeding(MessageOutput):
    pass

conference_guardrail_agent = Agent(
    name="Conference Output Guardrail",
    instructions=(
        "Validate that the agent output is a JSON object with the required conference fields:"
        " title (str), url (str), year (int), start_date (str), end_date (str), topics (list)."
        " Return a JSON object {\"validations\": {field: true/false, ...}}."
    ),
    output_type=ConferenceProceeding,
)


@output_guardrail
async def conference_output_guardrail(ctx: Any, agent: Agent, output: MessageOutput) -> GuardrailFunctionOutput:
    """Run the guardrail agent against `output.response` (expected to be JSON) and decide if tripwire triggered.

    Tripwire is triggered when any required field is missing or invalid.
    """
    result = await Runner.run(conference_guardrail_agent, output.response, context=getattr(ctx, "context", None))

    # result.validity is a dict of booleans from our fake runner
    validity = result.validity or {}
    tripwire = not all(validity.values()) if validity else True

    return GuardrailFunctionOutput(output_info=result.final_output, tripwire_triggered=tripwire)


# --- Demo ---
if __name__ == "__main__":
    import asyncio

    async def demo():
        # Good example
        good = MessageOutput(response=json.dumps({
            "title": "ExampleConf 2026",
            "url": "https://exampleconf.org",
            "year": 2026,
            "start_date": "2026-06-01",
            "end_date": "2026-06-05",
            "topics": ["AI", "ML"],
        }))

        # Bad example (missing year)
        bad = MessageOutput(response=json.dumps({
            "title": "BrokenConf",
            "url": "https://brokenconf.org",
            "start_date": "2026-06-01",
            "end_date": "2026-06-05",
            "topics": "AI,ML"
        }))

        good_out = await conference_output_guardrail(None, conference_guardrail_agent, good)
        bad_out = await conference_output_guardrail(None, conference_guardrail_agent, bad)

        print("Good validations:", good_out.output_info.response)
        print("Good tripwire:", good_out.tripwire_triggered)
        print("Bad validations:", bad_out.output_info.response)
        print("Bad tripwire:", bad_out.tripwire_triggered)

    asyncio.run(demo())
