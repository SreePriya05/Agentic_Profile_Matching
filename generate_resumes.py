"""Generate a reproducible fictional applicant pool."""

import random
from pathlib import Path

ROLES = [
    (
        "Frontend Developer",
        25,
        "React JavaScript",
        "storefront",
        "TypeScript AWS Redux CSS Jest Vue",
    ),
    (
        "Backend Developer",
        20,
        "Python SQL",
        "payments API",
        "AWS Django PostgreSQL Docker Java FastAPI",
    ),
    (
        "Full Stack Developer",
        20,
        "React Node.js",
        "booking platform",
        "JavaScript TypeScript AWS MongoDB SQL Docker",
    ),
    (
        "Data Scientist",
        10,
        "Python Pandas",
        "demand forecast",
        "SQL AWS PyTorch Spark Docker",
    ),
    (
        "DevOps Engineer",
        10,
        "Linux Docker",
        "deployment pipeline",
        "AWS Kubernetes Terraform Python Azure",
    ),
    (
        "QA Engineer",
        10,
        "Selenium Java",
        "test suite",
        "JavaScript Python SQL Jest Cypress",
    ),
    (
        "Mobile Developer",
        5,
        "Kotlin Android",
        "delivery app",
        "Java Swift Firebase AWS",
    ),
]


def generate(folder=Path("data/resumes")):
    folder.mkdir(parents=True, exist_ok=True)
    rng = random.Random(42)
    i = 0
    for role, count, core, project, options in ROLES:
        for j in range(count):
            first = [
                "John",
                "Jane",
                "Rahul",
                "Priya",
                "David",
                "Mei",
                "Luca",
                "Isha",
                "Noor",
                "Sam",
                "Asha",
                "Ravi",
                "Neha",
                "Kiran",
                "Alice",
                "Tom",
                "Raj",
                "Uma",
                "Leah",
                "Rajiv",
                "Mina",
                "Tara",
                "Elena",
                "Arun",
                "Quinn",
                "Sia",
                "Zara",
                "Ben",
                "Evan",
                "Theo",
                "Sana",
                "Maya",
                "Ria",
                "Liam",
                "Adam",
                "Anya",
                "Amy",
                "Alex",
                "Paul",
                "Kelly",
                "Nia",
                "Ian",
                "Mia",
                "Ava",
                "Logan",
                "Emma",
                "Ella",
                "Benji",
                "Aaron",
                "Amara",
                "Nick",
                "Joy",
                "Anna",
                "Tess",
                "Mark",
                "Joel",
                "Yuki",
                "Blake",
                "Chris",
                "Luna",
                "Pia",
                "Vera",
                "Lou",
                "Noah",
                "Ezra",
                "Leo",
                "Iris",
                "Chen",
                "Grace",
                "Sara",
                "Omar",
                "Ash",
                "Neil",
                "Kabir",
                "Max",
                "Roy",
                "Yara",
                "Hari",
                "June",
                "Mike",
                "Sofia",
                "Jill",
                "Dylan",
                "Eli",
                "Layla",
                "Lucas",
                "Jamie",
                "Alia",
                "Guy",
                "Kate",
                "Vikram",
                "Tyler",
                "Robin",
                "Ryan",
                "Jay",
                "Mo",
                "Reza",
                "Tia",
                "Remy",
                "Cole",
            ][i]
            last = [
                "Smith",
                "Patel",
                "Chen",
                "Wilson",
                "Reyes",
                "Jain",
                "Das",
                "Park",
                "Khan",
                "Silva",
            ][i // 10]
            i += 1
            extra = rng.sample(options.split(), rng.randint(1, 4))
            years = rng.randint(1, 8)
            if i == 1:
                years, extra = 7, ["AWS", "Redux", "Jest"]
            if i == 2:
                years, extra = 6, ["TypeScript", "AWS", "CSS"]
            skills = core.split() + extra
            product = rng.choice(
                ["regional", "multilingual", "enterprise", "subscription", "consumer"]
            )
            task = rng.choice(["Built", "Maintained", "Redesigned", "Tested"])
            context = [
                "pharmacy",
                "grocery",
                "travel",
                "education",
                "retail",
                "logistics",
                "publishing",
            ][i % 7]
            outcome = [
                "cut failed sessions",
                "reduced response time",
                "lowered weekly support requests",
                "reduced repeat incidents",
                "shortened release time",
            ][i % 5]
            second = [
                "order tracking",
                "a customer portal",
                "accessibility checks",
                "inventory reconciliation",
                "incident monitoring",
                "release checks",
            ][i % 6]
            stack = skills[1]
            if i <= 2 or i % 9 == 0:
                stack += f" and {skills[0]}"
            if len(extra) > 1 and i % 3 == 0:
                stack += f" with {extra[1]}"
            qualification = [
                "BSc Computer Science",
                "BE Information Technology",
                "MSc Computing",
                "Diploma in Software Engineering",
            ][i % 4]
            body = f"""# {first} {last}
Role: {role}
Experience: {years} years as {role}
Skills: {", ".join(skills)}
Project: {task} the {product} {project} for a {context} team using {skills[0]} and {extra[0]}. The rollout {outcome} by {9 + i * 7 % 30}%.
Project: Used {stack} for {second} across {2 + i % 14} client accounts.
Education: {qualification}
"""
            (folder / f"C{i:03}.md").write_text(body, encoding="utf8")


if __name__ == "__main__":
    generate()
