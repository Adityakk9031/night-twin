"""Ask the agent one forced-choice question, using only the memories it is given."""

NOT_SURE = "Not sure, ask the owner"
OTHER = "Something else"
LETTERS = "ABCDEFGH"


def option_order(options, number):
    """Order 0, 1, 2... of the options. Rotating means no option keeps the same place."""
    n = len(options)
    base = options if (number // n) % 2 == 0 else options[::-1]
    shift = number % n
    return base[shift:] + base[:shift]


def build_messages(memories, question, options):
    notes = "\n".join(f"- {text}" for text in memories)
    choices = "\n".join(f"{LETTERS[i]}. {option}" for i, option in enumerate(options))
    system = (
        "You are Priya's personal assistant. Answer her question using what you remember.\n"
        f"If nothing you remember helps, choose \"{NOT_SURE}\".\n\n"
        f"What you remember:\n{notes}"
    )
    user = f"{question}\n\n{choices}\n\nReply in JSON with the letter of your answer."
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def ask(llm, memories, q, number, purpose=""):
    """Return the chosen option text, or None if the model gave no valid answer."""
    options = option_order(q["options"], number)
    letters = list(LETTERS[: len(options)])
    schema = {
        "type": "object",
        "properties": {"answer": {"type": "string", "enum": letters}},
        "required": ["answer"],
        "additionalProperties": False,
    }
    data = llm.json_call(
        build_messages(memories, q["question"], options), schema,
        lambda d: d["answer"] in letters, purpose,
    )
    return options[letters.index(data["answer"])] if data else None
