"""Produce comparison texts with one first-appearance citation sequence per manuscript."""

from pathlib import Path
import re


OUTPUTS = Path(__file__).resolve().parent / "outputs"
INPUTS = (
    "comparative_discussion.md",
    "comparative_discussion_natural_academic.md",
    "comparative_discussion_concise_journal.md",
    "comparative_discussion_plain_scholarly.md",
)


def citation_numbers(group: str) -> list[int]:
    numbers = []
    for item in group.split(","):
        item = item.strip()
        if "-" in item or "–" in item:
            start, end = map(int, re.split(r"[-–]", item))
            numbers.extend(range(start, end + 1))
        else:
            numbers.append(int(item))
    return numbers


def format_numbers(numbers: list[int]) -> str:
    parts = []
    start = previous = numbers[0]
    for number in numbers[1:] + [None]:
        if number is not None and number == previous + 1:
            previous = number
            continue
        parts.append(f"{start}-{previous}" if previous - start >= 2 else ",".join(map(str, range(start, previous + 1))))
        start = previous = number
    return ",".join(parts)


def finalize(markdown: str, reference_block: str) -> str:
    body = markdown.split("## References\n", 1)[0]
    references = dict(
        (int(number), content)
        for number, content in re.findall(r"^(\d+)\. (.+)$", reference_block, flags=re.MULTILINE)
    )
    if set(references) != set(range(1, 14)):
        raise ValueError("Expected the 13 original comparator references")
    order = []

    def replace(match: re.Match) -> str:
        old_numbers = citation_numbers(match.group(1))
        for number in old_numbers:
            if number not in references:
                raise ValueError(f"Missing comparator reference: {number}")
            if number not in order:
                order.append(number)
        return "[" + format_numbers(sorted(order.index(number) + 5 for number in old_numbers)) + "]"

    body = re.sub(r"\[([1-9]\d*(?:\s*[-–,]\s*[1-9]\d*)*)\]", replace, body)
    if set(order) != set(references):
        raise ValueError(f"Unused comparator references: {set(references) - set(order)}")
    ref_text = "\n\n".join(f"{index}. {references[old]}" for index, old in enumerate(order, 5))
    return body.rstrip() + "\n\n## References\n\n" + ref_text + "\n"


def main() -> None:
    reference_block = (OUTPUTS / INPUTS[0]).read_text(encoding="utf-8").split("## References\n", 1)[1]
    for name in INPUTS:
        source = OUTPUTS / name
        destination = OUTPUTS / name.replace(".md", " - REFERENCES CORRECTED.md")
        destination.write_text(finalize(source.read_text(encoding="utf-8"), reference_block), encoding="utf-8")
        print(destination)


if __name__ == "__main__":
    main()
