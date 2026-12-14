"""Form rules for accounts: full name, username, email, password and the security question.

Sign-up, the password reset and the account security page all use these functions, so
each rule is written once. The server is the one that checks; HTML attributes on the
forms are only a hint for the browser.
"""

import re
import unicodedata

from app.auth.models import EMAIL_MAX, NAME_MAX

NAME_MIN = 2
PASSWORD_MIN, PASSWORD_MAX = 8, 128
ANSWER_MIN, ANSWER_MAX = 2, 100

# Letters only, with one space, apostrophe, dot or dash between parts ("Ayşe Nur", "O'Brien").
NAME_PATTERN = re.compile(r"[^\W\d_]+(?:[ '’.-][^\W\d_]+)*")
# 3 to 32 characters; letters and digits, with one dot, dash or underscore between them.
# Only sign-up checks this: older usernames such as "demo.pm" keep signing in.
USERNAME_PATTERN = re.compile(r"(?=.{3,32}$)[a-z0-9]+(?:[._-][a-z0-9]+)*")
EMAIL_PATTERN = re.compile(r"[a-z0-9._%+-]+@[a-z0-9-]+(?:\.[a-z0-9-]+)*\.[a-z]{2,}")

# The user picks one. The key is stored; the text is only shown.
SECURITY_QUESTIONS = {
    "favorite_book": "What is your favorite book?",
    "first_pet": "What was the name of your first pet?",
    "favorite_teacher": "What is the surname of your favorite teacher?",
}

# Turkish dotted capital I and dotless small i become a plain "i" before casefold, so
# "İzmir", "IZMIR" and "ızmir" are the same answer.
_TURKISH_I = str.maketrans({"İ": "i", "ı": "i"})


def collapse_spaces(text: str) -> str:
    """Drop leading and trailing whitespace and turn every run of whitespace into one space."""
    return " ".join(text.split())


def normalize_answer(answer: str) -> str:
    """The form of a security answer that is hashed and compared."""
    answer = unicodedata.normalize("NFKC", answer)
    return collapse_spaces(answer.translate(_TURKISH_I).casefold())


def validate_name(name: str) -> str | None:
    if not name:
        return "Full name is required."
    if not NAME_MIN <= len(name) <= NAME_MAX:
        return f"Full name must be {NAME_MIN} to {NAME_MAX} characters."
    if not NAME_PATTERN.fullmatch(name):
        return "Full name: letters only, with a space, apostrophe, dot or dash between the parts."
    return None


def validate_username(username: str) -> str | None:
    if not USERNAME_PATTERN.fullmatch(username):
        return "Username: 3 to 32 characters; letters and digits, with a dot, dash or underscore between them."
    return None


def validate_email(email: str) -> str | None:
    if len(email) > EMAIL_MAX:
        return f"Email must be at most {EMAIL_MAX} characters."
    if ".." in email or not EMAIL_PATTERN.fullmatch(email):
        return "Enter a valid email address."
    return None


def validate_password(password: str, confirm: str, *identities: str | None) -> str | None:
    """The one password rule, for sign-up and reset. The password is checked as typed, never trimmed.

    `identities` are the username and the email: the password may not be either of them. They
    are stored in lower case and a password needs a capital letter, so the comparison ignores case.
    """
    if not PASSWORD_MIN <= len(password) <= PASSWORD_MAX:
        return f"Password must be {PASSWORD_MIN} to {PASSWORD_MAX} characters."
    if any(c.isspace() for c in password):
        return "Password must not contain spaces."
    if not any(c.islower() for c in password):
        return "Password must contain a lowercase letter."
    if not any(c.isupper() for c in password):
        return "Password must contain an uppercase letter."
    if not any(c.isdigit() for c in password):
        return "Password must contain a digit."
    if any(identity and password.casefold() == identity.casefold() for identity in identities):
        return "Password must not be the same as your username or email."
    if password != confirm:
        return "The two passwords do not match."
    return None


def validate_security_answer(question_key: str, answer: str) -> str | None:
    """`answer` is already normalized."""
    if question_key not in SECURITY_QUESTIONS:
        return "Pick a security question from the list."
    if not ANSWER_MIN <= len(answer) <= ANSWER_MAX:
        return f"The answer must be {ANSWER_MIN} to {ANSWER_MAX} characters."
    return None
