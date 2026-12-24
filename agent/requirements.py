
import re
import math


class TaskRequirementExtractor:

    NUMBER_WORDS = {
        "zero": 0,
        "one": 1,
        "two": 2,
        "three": 3,
        "four": 4,
        "five": 5,
        "six": 6,
        "seven": 7,
        "eight": 8,
        "nine": 9,
        "ten": 10,
        "eleven": 11,
        "twelve": 12,
        "thirteen": 13,
        "fourteen": 14,
        "fifteen": 15,
        "sixteen": 16,
        "seventeen": 17,
        "eighteen": 18,
        "nineteen": 19,
        "twenty": 20,
        "thirty": 30,
        "forty": 40,
        "fifty": 50,
        "sixty": 60,
        "seventy": 70,
        "eighty": 80,
        "ninety": 90
    }

    UNIT_FACTORS = {
        "m": 1.0,
        "metre": 1.0,
        "metres": 1.0,
        "meter": 1.0,
        "meters": 1.0,
        "ft": 0.3048,
        "foot": 0.3048,
        "feet": 0.3048
    }

    def number_pattern(self):

        words = "|".join(self.NUMBER_WORDS)

        return (
            rf"(?:\d+(?:\.\d+)?|"
            rf"(?:{words})(?:[- ](?:{words}))?)"
        )

    def parse_number(self, value):

        value = value.lower().strip()

        try:

            number = float(value)

        except ValueError:

            parts = re.split(r"[- ]+", value)

            if any(
                part not in self.NUMBER_WORDS
                for part in parts
            ):

                raise ValueError(
                    "Unsupported number expression."
                )

            if len(parts) == 2:

                first = self.NUMBER_WORDS[parts[0]]
                second = self.NUMBER_WORDS[parts[1]]

                if (
                    first < 20
                    or first % 10 != 0
                    or not 1 <= second <= 9
                ):

                    raise ValueError(
                        "Unsupported number expression."
                    )

            number = sum(
                self.NUMBER_WORDS[part]
                for part in parts
            )

        if not math.isfinite(number):

            raise ValueError("Invalid number.")

        return number

    def extract_vehicle_count(self, task):

        pattern = (
            rf"\b({self.number_pattern()})\s+"
            r"(?:x500\s+)?"
            r"(?:uavs?|drones?|vehicles?)\b"
        )

        matches = re.findall(
            pattern,
            task,
            flags=re.IGNORECASE
        )

        counts = set()

        for match in matches:

            count = self.parse_number(match)

            if not float(count).is_integer():

                raise ValueError(
                    "Vehicle count must be an integer."
                )

            counts.add(int(count))

        if len(counts) > 1:

            raise ValueError(
                "Conflicting vehicle count requirements."
            )

        if counts:

            return counts.pop()

        return None

    def extract_spacing(self, task):

        units = "|".join(
            sorted(
                self.UNIT_FACTORS,
                key=len,
                reverse=True
            )
        )

        distance = (
            rf"({self.number_pattern()})"
            rf"\s*({units})\b"
        )

        patterns = [
            distance + r"\s+apart\b",
            r"\bseparated\s+by\s+" + distance,
            r"\bspacing\s+(?:of\s+)?" + distance
        ]

        distances = set()

        for pattern in patterns:

            matches = re.findall(
                pattern,
                task,
                flags=re.IGNORECASE
            )

            for value, unit in matches:

                number = self.parse_number(value)

                metres = (
                    number
                    * self.UNIT_FACTORS[unit.lower()]
                )

                distances.add(round(metres, 9))

        if len(distances) > 1:

            raise ValueError(
                "Conflicting spacing requirements."
            )

        if distances:

            return distances.pop()

        return None

    def extract_world_name(self, task):

        matches = re.findall(
            r"\b(?:called|named)\s+"
            r"['\"]?([A-Za-z0-9_]+)\b",
            task,
            flags=re.IGNORECASE
        )

        names = set(matches)

        if len(names) > 1:

            raise ValueError(
                "Conflicting world name requirements."
            )

        if names:

            return names.pop()

        return None

    def extract_headless(self, task):

        negative_pattern = (
            r"\b(?:headless|"
            r"without\s+(?:a\s+)?"
            r"(?:graphical interface|gui)|"
            r"no\s+(?:graphical interface|gui))\b"
        )

        headless = bool(
            re.search(
                negative_pattern,
                task,
                flags=re.IGNORECASE
            )
        )

        remaining = re.sub(
            negative_pattern,
            "",
            task,
            flags=re.IGNORECASE
        )

        graphical = bool(
            re.search(
                r"\b(?:graphical|gui)\b",
                remaining,
                flags=re.IGNORECASE
            )
        )

        if headless and graphical:

            raise ValueError(
                "Conflicting graphical requirements."
            )

        if headless:
            return True

        if graphical:
            return False

        return None

    def extract(self, task):

        if (
            not isinstance(task, str)
            or not task.strip()
        ):

            raise ValueError(
                "Task must be a non-empty string."
            )

        requirements = {
            "vehicle_count": (
                self.extract_vehicle_count(task)
            ),
            "spacing_m": (
                self.extract_spacing(task)
            ),
            "world_name": (
                self.extract_world_name(task)
            ),
            "headless": (
                self.extract_headless(task)
            )
        }

        return {
            name: value
            for name, value in requirements.items()
            if value is not None
        }
