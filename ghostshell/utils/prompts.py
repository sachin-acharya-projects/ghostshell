import asyncio
from typing import Any, List, Optional, Sequence

import questionary

# Custom style for GhostShell prompts
GHOSTSHELL_STYLE = questionary.Style(
    [
        ("qmark", "fg:#00ffff bold"),  # Question mark color
        ("question", "bold"),  # Question text
        ("answer", "fg:#00ffff bold"),  # Submitted answer color
        ("pointer", "fg:#00ffff bold"),  # Pointer (>) color
        ("highlighted", "fg:#00ffff bold"),  # Currently highlighted option
        ("selected", "fg:#00ffff"),  # Selected item (in checkbox)
        ("separator", "fg:#cc5454"),
        ("instruction", "fg:#858585 italic"),  # Helper text
        ("text", ""),
        ("disabled", "fg:#858585 italic"),
    ]
)


async def text_prompt(message: str, default: str = "") -> str:
    """Prompt the user for text input with a newline and indicator."""
    return str(
        await questionary.text(
            f"{message}\n>>>",
            default=default,
            style=GHOSTSHELL_STYLE,
        ).ask_async()
        or ""
    )


async def select_prompt(
    message: str,
    choices: Sequence[str | questionary.Choice | dict[str, Any]],
    default: Optional[str] = None,
) -> Any:
    """Prompt the user to select one item from a list."""
    return await questionary.select(
        message,
        choices=choices,
        default=default,
        style=GHOSTSHELL_STYLE,
    ).ask_async()


async def checkbox_prompt(
    message: str,
    choices: Sequence[str | questionary.Choice | dict[str, Any]],
) -> List[Any]:
    """Prompt the user to select multiple items from a list."""
    return list(
        await questionary.checkbox(
            message,
            choices=choices,
            style=GHOSTSHELL_STYLE,
        ).ask_async()
        or []
    )


async def confirm_prompt(message: str, default: bool = True) -> bool:
    """Prompt the user for a Yes/No confirmation."""
    return bool(
        await questionary.confirm(
            message,
            default=default,
            style=GHOSTSHELL_STYLE,
        ).ask_async()
    )


async def _main() -> None:
    """Demonstrate each prompt type."""
    print("--- GhostShell Prompt Demonstration ---\n")

    # Text Prompt
    name = await text_prompt("What is your name?", default="Hacker")
    print(f"Result: {name}\n")

    # Select Prompt
    color = await select_prompt(
        "Choose a theme color:",
        choices=["Green (Matrix)", "Blue (Cyber)", "Red (Warning)", "White (Classic)"],
    )
    print(f"Result: {color}\n")

    # Checkbox Prompt
    features = await checkbox_prompt(
        "Select features to enable:",
        choices=[
            questionary.Choice("Persistence", checked=True),
            "Keylogger",
            "Screen Capture",
            "Self-Destruct",
        ],
    )
    print(f"Result: {features}\n")

    # Confirm Prompt
    confirm = await confirm_prompt("Deploy payload now?")
    print(f"Result: {confirm}\n")


if __name__ == "__main__":
    try:
        asyncio.run(_main())
    except KeyboardInterrupt:
        print("\nDemo cancelled.")
