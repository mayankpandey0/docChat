"""
test_brain_verify.py — Dummy file to verify Brain OS watcher
"""

def greet(name: str) -> str:
    """Returns a greeting message."""
    return f"Hello, {name}! Brain OS is watching you 🧠"


def add(a: int, b: int) -> int:
    """Adds two numbers."""
    return a + b


class DummyCalculator:
    """A simple calculator to test node creation."""

    def __init__(self):
        self.history = []

    def calculate(self, a, b, op="+"):
        if op == "+":
            result = a + b
        elif op == "-":
            result = a - b
        elif op == "*":
            result = a * b
        else:
            result = a / b
        self.history.append(f"{a} {op} {b} = {result}")
        return result

    def show_history(self):
        return self.history


if __name__ == "__main__":
    print(greet("Admin"))
    calc = DummyCalculator()
    print(calc.calculate(10, 5, "+"))
    print(calc.calculate(10, 5, "*"))
    print(calc.show_history())
