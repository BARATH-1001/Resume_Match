import pandas as pd
import pytest

from resumematch.skills import SKILLS, canonical, extract

CASES = [
    ("Skills: Python, R, SQL, Tableau and Power BI", {"python", "r", "sql", "tableau", "power bi"}),
    ("Managed R&D budget at Building R in Chennai", set()),
    ("I excel at customer service and go above and beyond", set()),
    ("Proficient in MS Excel, MS Word and PowerPoint", {"excel", "word", "powerpoint"}),
    ("Head chef at a 5-star hotel; trained new chef staff", set()),
    ("Configuration management with Chef, Puppet and Ansible", {"chef", "puppet", "ansible"}),
    ("Backend services in Golang and C++; scripts in C#", {"go", "c++", "c#"}),
    ("Programming languages: C, Java, Go", {"c", "java", "go"}),
    ("Received a grade C in maths; Class C licence", set()),
    ("Built ETL pipelines with Apache Airflow, Spark and Kafka on AWS",
     {"etl", "airflow", "spark", "kafka", "aws"}),
    ("Improved airflow in HVAC systems for the plant", set()),
    ("Experience with sklearn, pandas, numpy and TensorFlow/Keras",
     {"scikit-learn", "pandas", "numpy", "tensorflow", "keras"}),
    ("Databases: MySQL, PostgreSQL, MS SQL Server, MongoDB",
     {"mysql", "postgresql", "sql server", "mongodb"}),
    ("Node.js and Express.js REST APIs with React front end",
     {"node.js", "express", "rest api", "react"}),
    ("Manual testing, Selenium WebDriver, TestNG and JMeter; wrote test cases",
     {"manual testing", "selenium", "testng", "jmeter", "test cases"}),
    ("Designed wireframes in Figma and Adobe XD", {"wireframing", "figma", "adobe xd"}),
    ("I enjoy networking with people", set()),
    ("Students react well to games", set()),
    ("Go-to-market strategy and Spark new energy", set()),
    ("Java script and JavaScript are the same thing", {"javascript"}),
]


@pytest.mark.parametrize(("text", "gold"), CASES)
def test_extract_cases(text, gold):
    assert set(extract(text)) == gold


def test_order_and_no_duplicates():
    assert extract("SQL, Python, sql and python again") == ["sql", "python"]


def test_empty_input():
    assert extract("") == []
    assert extract(None) == []


def test_canonical_merges_dataset_spellings():
    assert canonical("golang") == "go"
    assert canonical("PowerBI") == "power bi"
    assert canonical("unify") is None  # dropped: not detectable in free text
    assert all(canonical(k) == k for k in SKILLS)


@pytest.mark.parametrize("name", ["heldout_gold.csv", "ambiguous_gold.csv"])
def test_hand_labelled_sets_stay_accurate(name):
    g = pd.read_csv(f"tests/data/{name}")
    found = [k in extract(t) for k, t in zip(g["skill"], g["snippet"], strict=True)]
    truth = (g["is_skill"] == 1).tolist()
    tp = sum(f and t for f, t in zip(found, truth, strict=True))
    fp = sum(f and not t for f, t in zip(found, truth, strict=True))
    fn = sum(t and not f for f, t in zip(found, truth, strict=True))
    assert tp / (tp + fp) >= 0.9
    assert tp / (tp + fn) >= 0.9
