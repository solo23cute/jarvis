"""Everyday utilities: calculator, unit conversions, dice and little extras.

Most open-source Jarvis assistants ship a pocket set of small tools like
these; Jarvis had the big features but not the small ones. Everything here
is original, offline and uses only the Python standard library — no
accounts, no API keys, no network. Say or type things like:
"calculate 23 times 4 plus 5", "convert 5 miles to kilometres",
"roll 2d6", "flip a coin", "tell me a joke", "give me a fun fact".
"""
import ast
import math
import operator
import random
import re


# ------------------------------------------------------------------ numbers

def _fmt(value):
    """Format a number the way a person would say it."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    if math.isfinite(number) and abs(number - round(number)) < 1e-9 and abs(number) < 1e15:
        return str(int(round(number)))
    text = "%.6g" % number
    return text


# ------------------------------------------------------------------ calculator

_BIN_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

_UNARY_OPS = {ast.UAdd: operator.pos, ast.USub: operator.neg}

_FUNCS = {
    "sqrt": math.sqrt,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "log": math.log,
    "log10": math.log10,
    "exp": math.exp,
    "abs": abs,
    "round": round,
    "floor": math.floor,
    "ceil": math.ceil,
}

_CONSTS = {"pi": math.pi, "e": math.e, "tau": math.tau}


def _eval_node(node):
    if isinstance(node, ast.Expression):
        return _eval_node(node.body)
    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return node.value
        raise ValueError("only numbers are allowed")
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
        left = _eval_node(node.left)
        right = _eval_node(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > 1000:
            raise ValueError("that power is too big to work out safely")
        result = _BIN_OPS[type(node.op)](left, right)
        if isinstance(result, float) and not math.isfinite(result):
            raise ValueError("the answer is too big to say")
        return result
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
        return _UNARY_OPS[type(node.op)](_eval_node(node.operand))
    if isinstance(node, ast.Name) and node.id in _CONSTS:
        return _CONSTS[node.id]
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        name = node.func.id
        if name == "factorial" and len(node.args) == 1 and not node.keywords:
            arg = _eval_node(node.args[0])
            if arg != int(arg) or arg < 0 or arg > 1000:
                raise ValueError("factorial needs a whole number from 0 to 1000")
            return math.factorial(int(arg))
        if name in _FUNCS and not node.keywords:
            return _FUNCS[name](*[_eval_node(arg) for arg in node.args])
    raise ValueError("I cannot work that out")


def _clean_expression(text):
    expr = str(text or "").strip().lower().rstrip("?.! ")
    if expr.endswith("="):
        expr = expr[:-1].strip()
    expr = expr.replace(",", "")
    expr = re.sub(r"(\d+(?:\.\d+)?)\s*%\s*of\s+", r"(\1 / 100) * ", expr)
    expr = re.sub(r"(\d+(?:\.\d+)?)\s*%\s*$", r"(\1 / 100)", expr)
    expr = re.sub(r"\bmultiplied by\b", "*", expr)
    expr = re.sub(r"\bdivided by\b", "/", expr)
    expr = re.sub(r"\btimes\b", "*", expr)
    expr = re.sub(r"\bplus\b", "+", expr)
    expr = re.sub(r"\bminus\b", "-", expr)
    expr = re.sub(r"(\d)\s*x\s*(\d)", r"\1 * \2", expr)
    return expr.strip()


def calculate(expression=""):
    """Work out a maths sum, like '23 * 4 + 5', 'sqrt(144)', '15% of 240' or '2 to the power of 10' written as 2**10."""
    expr = _clean_expression(expression)
    if not expr:
        return "Give me a sum to work out, like 'calculate 23 times 4 plus 5'."
    try:
        tree = ast.parse(expr, mode="eval")
        result = _eval_node(tree)
    except ZeroDivisionError:
        return "That one divides by zero, which has no answer."
    except (ValueError, SyntaxError, TypeError, OverflowError) as exc:
        return "I could not work out '%s'. %s." % (str(expression).strip(), exc)
    return "%s = %s" % (expr, _fmt(result))


# ------------------------------------------------------------------ conversions

# category -> {canonical unit: (factor to the category base unit, spoken name)}
_LINEAR = {
    "length": {
        "millimetre": (0.001, "millimetres"), "centimetre": (0.01, "centimetres"),
        "metre": (1.0, "metres"), "kilometre": (1000.0, "kilometres"),
        "inch": (0.0254, "inches"), "foot": (0.3048, "feet"),
        "yard": (0.9144, "yards"), "mile": (1609.344, "miles"),
    },
    "mass": {
        "milligram": (0.001, "milligrams"), "gram": (1.0, "grams"),
        "kilogram": (1000.0, "kilograms"), "tonne": (1000000.0, "tonnes"),
        "ounce": (28.349523125, "ounces"), "pound": (453.59237, "pounds"),
        "stone": (6350.29318, "stone"),
    },
    "volume": {
        "millilitre": (0.001, "millilitres"), "litre": (1.0, "litres"),
        "teaspoon": (0.00492892159375, "teaspoons"),
        "tablespoon": (0.01478676478125, "tablespoons"),
        "cup": (0.2365882365, "cups"),
        "fluid ounce": (0.0295735295625, "fluid ounces"),
        "pint": (0.473176473, "pints"), "quart": (0.946352946, "quarts"),
        "gallon": (3.785411784, "gallons"),
    },
    "speed": {
        "metres per second": (1.0, "metres per second"),
        "kilometres per hour": (1.0 / 3.6, "kilometres per hour"),
        "miles per hour": (0.44704, "miles per hour"),
        "knot": (0.514444444, "knots"),
    },
    "time": {
        "second": (1.0, "seconds"), "minute": (60.0, "minutes"),
        "hour": (3600.0, "hours"), "day": (86400.0, "days"),
        "week": (604800.0, "weeks"),
    },
    "data": {
        "bit": (0.125, "bits"), "byte": (1.0, "bytes"),
        "kilobyte": (1024.0, "kilobytes"), "megabyte": (1024.0 ** 2, "megabytes"),
        "gigabyte": (1024.0 ** 3, "gigabytes"), "terabyte": (1024.0 ** 4, "terabytes"),
    },
}

_ALIASES = {
    "mm": "millimetre", "millimeter": "millimetre", "millimeters": "millimetre", "millimetres": "millimetre",
    "cm": "centimetre", "centimeter": "centimetre", "centimeters": "centimetre", "centimetres": "centimetre",
    "m": "metre", "meter": "metre", "meters": "metre", "metres": "metre",
    "km": "kilometre", "kilometer": "kilometre", "kilometers": "kilometre", "kilometres": "kilometre",
    "in": "inch", "inches": "inch", "inch": "inch",
    "ft": "foot", "feet": "foot", "foot": "foot",
    "yd": "yard", "yards": "yard", "yard": "yard",
    "mi": "mile", "miles": "mile", "mile": "mile",
    "mg": "milligram", "milligrams": "milligram", "milligram": "milligram",
    "g": "gram", "grams": "gram", "gram": "gram",
    "kg": "kilogram", "kilograms": "kilogram", "kilogram": "kilogram",
    "t": "tonne", "tonnes": "tonne", "tonne": "tonne", "metric ton": "tonne",
    "oz": "ounce", "ounces": "ounce", "ounce": "ounce",
    "lb": "pound", "lbs": "pound", "pounds": "pound", "pound": "pound",
    "stone": "stone", "stones": "stone",
    "ml": "millilitre", "milliliter": "millilitre", "milliliters": "millilitre", "millilitres": "millilitre",
    "l": "litre", "liter": "litre", "liters": "litre", "litres": "litre", "litre": "litre",
    "tsp": "teaspoon", "teaspoons": "teaspoon", "teaspoon": "teaspoon",
    "tbsp": "tablespoon", "tablespoons": "tablespoon", "tablespoon": "tablespoon",
    "cups": "cup", "cup": "cup",
    "fl oz": "fluid ounce", "fluid ounces": "fluid ounce", "fluid ounce": "fluid ounce",
    "pints": "pint", "pint": "pint", "quarts": "quart", "quart": "quart",
    "gallons": "gallon", "gallon": "gallon",
    "m/s": "metres per second", "metres per second": "metres per second", "meters per second": "metres per second",
    "km/h": "kilometres per hour", "kmh": "kilometres per hour", "kilometres per hour": "kilometres per hour",
    "kilometers per hour": "kilometres per hour",
    "mph": "miles per hour", "miles per hour": "miles per hour",
    "knots": "knot", "knot": "knot", "kn": "knot",
    "s": "second", "sec": "second", "secs": "second", "seconds": "second", "second": "second",
    "min": "minute", "mins": "minute", "minutes": "minute", "minute": "minute",
    "h": "hour", "hr": "hour", "hrs": "hour", "hours": "hour", "hour": "hour",
    "days": "day", "day": "day", "weeks": "week", "week": "week",
    "bits": "bit", "bit": "bit", "bytes": "byte", "byte": "byte", "b": "byte",
    "kb": "kilobyte", "kilobytes": "kilobyte", "kilobyte": "kilobyte",
    "mb": "megabyte", "megabytes": "megabyte", "megabyte": "megabyte",
    "gb": "gigabyte", "gigabytes": "gigabyte", "gigabyte": "gigabyte",
    "tb": "terabyte", "terabytes": "terabyte", "terabyte": "terabyte",
    "celsius": "celsius", "centigrade": "celsius", "c": "celsius",
    "fahrenheit": "fahrenheit", "f": "fahrenheit", "kelvin": "kelvin", "k": "kelvin",
}

_TEMPERATURE = ("celsius", "fahrenheit", "kelvin")


def _unit_category(canonical):
    if canonical in _TEMPERATURE:
        return "temperature"
    for category, units in _LINEAR.items():
        if canonical in units:
            return category
    return None


def _convert_temperature(value, from_unit, to_unit):
    if from_unit == "celsius":
        celsius = value
    elif from_unit == "fahrenheit":
        celsius = (value - 32.0) * 5.0 / 9.0
    else:
        celsius = value - 273.15
    if to_unit == "celsius":
        return celsius
    if to_unit == "fahrenheit":
        return celsius * 9.0 / 5.0 + 32.0
    return celsius + 273.15


def convert_units(value=0, from_unit="", to_unit=""):
    """Convert between everyday units, like convert_units(5, 'miles', 'km') or convert_units(100, 'celsius', 'fahrenheit'). Length, mass, volume, speed, time, data and temperature."""
    if (not from_unit or not to_unit) and isinstance(value, str):
        match = re.search(r"(-?\d+(?:\.\d+)?)\s+(.+?)\s+(?:to|in|=)\s+(.+)$", value.strip().lower())
        if match:
            value, from_unit, to_unit = match.group(1), match.group(2), match.group(3)
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "Give me a number and two units, like 'convert 5 miles to kilometres'."
    source = _ALIASES.get(str(from_unit).strip().lower())
    target = _ALIASES.get(str(to_unit).strip().lower())
    if source is None:
        return "I do not know the unit '%s' yet." % str(from_unit).strip()
    if target is None:
        return "I do not know the unit '%s' yet." % str(to_unit).strip()
    source_kind = _unit_category(source)
    target_kind = _unit_category(target)
    if source_kind != target_kind:
        return "%s and %s measure different things, so I cannot convert between them." % (source, target)
    if source_kind == "temperature":
        result = _convert_temperature(number, source, target)
        return "%s degrees %s is %s degrees %s." % (_fmt(number), source, _fmt(result), target)
    factor_from, name_from = _LINEAR[source_kind][source]
    factor_to, name_to = _LINEAR[source_kind][target]
    result = number * factor_from / factor_to
    return "%s %s is %s %s." % (_fmt(number), name_from, _fmt(result), name_to)


# ------------------------------------------------------------------ chance tools

def roll_dice(notation="1d6"):
    """Roll dice in the usual shorthand, like roll_dice('2d6') or roll_dice('d20'). Returns each roll and the total."""
    match = re.fullmatch(r"\s*(\d*)\s*d\s*(\d+)\s*([+-]\s*\d+)?\s*", str(notation or "").lower())
    if not match:
        return "Use dice shorthand like '2d6' (two six-sided dice) or 'd20'."
    count = int(match.group(1) or 1)
    sides = int(match.group(2))
    modifier = int(match.group(3).replace(" ", "")) if match.group(3) else 0
    if count < 1 or count > 100:
        return "I can roll between 1 and 100 dice at once."
    if sides < 2 or sides > 1000:
        return "Dice need between 2 and 1000 sides."
    rolls = [random.randint(1, sides) for _ in range(count)]
    total = sum(rolls) + modifier
    text = "Rolled %s: %s" % (match.group(0).strip() or notation, ", ".join(str(r) for r in rolls))
    if modifier:
        text += " (%+d)" % modifier
    if count > 1 or modifier:
        text += " = %d" % total
    return text + "."


def flip_coin(times=1):
    """Flip a coin once, or several times: flip_coin(10) reports how many heads and tails came up."""
    try:
        flips = int(times)
    except (TypeError, ValueError):
        return "Tell me how many coins to flip, like 'flip a coin' or 'flip 10 coins'."
    if flips < 1 or flips > 1000:
        return "I can flip between 1 and 1000 coins at a time."
    results = [random.choice(("Heads", "Tails")) for _ in range(flips)]
    if flips == 1:
        return "It's %s." % results[0]
    return "Flipped %d coins: %d heads and %d tails." % (flips, results.count("Heads"), results.count("Tails"))


def random_number(minimum=0, maximum=100):
    """Pick a random whole number between two values, like random_number(1, 6) for a single die."""
    try:
        low = int(minimum)
        high = int(maximum)
    except (TypeError, ValueError):
        return "Give me two whole numbers, like 'random number between 1 and 100'."
    if low > high:
        low, high = high, low
    return "I picked %d (between %d and %d)." % (random.randint(low, high), low, high)


def pick_one(choices=""):
    """Pick one option from a list for you: pick_one('pizza, tacos, salad') settles a hard decision fairly."""
    options = [part.strip() for part in re.split(r",|\bor\b", str(choices or "")) if part.strip()]
    if len(options) < 2:
        return "Give me at least two options separated by commas, like 'pizza, tacos, salad'."
    return "I pick: %s." % random.choice(options)


# ------------------------------------------------------------------ jokes and facts

_JOKES = [
    "Why did the robot go on holiday? It needed to recharge its batteries.",
    "Why do programmers prefer dark mode? Because light attracts bugs.",
    "What does a bear use to keep its fur neat? A bear comb — it comes with the territory.",
    "Why did the smartphone go to the doctor? It had a bad case of app-endicitis.",
    "How does a computer get drunk? It takes screenshots.",
    "Why did the teddy bear say no to dessert? It was already stuffed.",
    "What do you call a robot who always takes the long way round? R2 detour.",
    "Why did the maths book look sad? It had too many problems.",
    "What did the ocean say to the beach? Nothing, it just waved.",
    "Why did the cookie go to the doctor? It was feeling crumby.",
    "How do robots eat guacamole? With computer chips.",
    "What do you call a bear with no teeth? A gummy bear.",
    "Why did the scarecrow win an award? It was outstanding in its field.",
    "What does a cloud wear under its coat? Thunderwear.",
]

_FACTS = [
    "Honey never spoils. Pots of honey found in ancient Egyptian tombs were still edible thousands of years later.",
    "Octopuses have three hearts, and two of them stop beating when the octopus swims.",
    "Bananas are berries in the botanical sense, but strawberries are not.",
    "The first computer programmer was Ada Lovelace, who wrote an algorithm in the 1840s for a machine that had not been built yet.",
    "A day on Venus is longer than a year on Venus, because it spins so slowly.",
    "Sea otters hold hands while they sleep so they do not drift away from each other.",
    "The dot over the letter 'i' has its own name: it is called a tittle.",
    "Sound travels about four times faster in water than it does in air.",
    "A group of flamingos is called a flamboyance.",
    "The Great Wall of China is held together in places by sticky rice mortar.",
    "Hot water can sometimes freeze faster than cold water. Scientists call this the Mpemba effect.",
    "There are more possible chess games than there are atoms in the observable universe.",
]


def tell_joke():
    """Tell a short, clean joke. Ask for another one any time."""
    return random.choice(_JOKES)


def fun_fact():
    """Share a short fun fact."""
    return random.choice(_FACTS)


TOOLS = {
    "calculate": calculate,
    "convert_units": convert_units,
    "roll_dice": roll_dice,
    "flip_coin": flip_coin,
    "random_number": random_number,
    "pick_one": pick_one,
    "tell_joke": tell_joke,
    "fun_fact": fun_fact,
}
