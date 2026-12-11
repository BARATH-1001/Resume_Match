"""Map messy job titles to clear IT roles.

Rules are checked in order; the first match wins, so specific roles come before broad ones
("Java Full Stack Developer" -> Full Stack Developer, not Java Developer).
Titles that match nothing are not IT roles for this project (or too vague) and are dropped.
"""

from __future__ import annotations

import re

# (role, family, regex on the lower-cased title)
RULES: list[tuple[str, str, str]] = [
    # ---- data & AI
    ("Data Scientist", "Data & AI", r"data scien|\bdata science\b"),
    ("Machine Learning Engineer", "Data & AI",
     r"machine learning|\bml\b|\bmlops\b|deep learning|\bai\b|artificial intelligence|"
     r"gen ?ai|\bllm\b|\bnlp\b|computer vision"),
    ("Data Engineer", "Data & AI",
     r"data engineer|big data|\betl\b|data platform|data pipeline|databricks|snowflake|"
     r"spark developer|hadoop|data warehouse|\bdwh\b|data architect|data model"),
    ("Data Analyst", "Data & AI", r"data analy|analytics|\bmis\b|reporting analyst"),
    ("BI Developer", "Data & AI", r"power ?bi|tableau|\bbi\b|business intelligence|qlik"),
    ("Database Administrator", "Data & AI",
     r"\bdba\b|database admin|database engineer|sql developer|pl/?sql|oracle developer"),
    ("Business Analyst", "Product & Business", r"business analy|\bba\b|functional analyst"),
    # ---- security / cloud / infra
    ("Cybersecurity Engineer", "Security",
     r"secur|cyber|\bsoc\b|penetration|pentest|vapt|ethical hack|\biam\b|siem"),
    ("DevOps Engineer", "Cloud & Infrastructure",
     r"devops|devsecops|site reliability|\bsre\b|platform engineer|build.*release|"
     r"release engineer|kubernetes"),
    ("Cloud Engineer", "Cloud & Infrastructure",
     r"cloud|\baws\b|azure(?! data)|\bgcp\b"),
    ("Network / System Administrator", "Cloud & Infrastructure",
     r"network|system admin|sysadmin|linux admin|windows admin|infrastructure|"
     r"\bnoc\b|server admin|it admin"),
    ("IT Support Engineer", "Cloud & Infrastructure",
     r"support engineer|technical support|it support|desktop support|help ?desk|"
     r"service desk|application support|production support|l1|l2 support"),
    # ---- testing
    ("QA / Test Engineer", "Testing",
     r"\bqa\b|quality assurance|test|sdet|automation engineer|selenium|tester"),
    # ---- design & product
    ("UI/UX Designer", "Design & Product", r"ui ?/ ?ux|\bux\b|ui designer|product designer|"
     r"user experience|interaction designer|visual designer"),
    ("Product Manager", "Design & Product", r"product manager|product owner|\bproduct lead"),
    ("Project / Delivery Manager", "Management",
     r"project manager|program manager|delivery manager|scrum master|\bpmo\b|"
     r"engineering manager|delivery lead"),
    # ---- enterprise platforms
    ("Salesforce Developer", "Enterprise Platforms", r"salesforce|\bsfdc\b"),
    ("SAP Consultant", "Enterprise Platforms", r"\bsap\b|abap|hana"),
    ("ServiceNow / CRM Developer", "Enterprise Platforms",
     r"servicenow|dynamics 365|\bcrm\b|pega|sharepoint|power platform|power apps"),
    # ---- mobile
    ("Android Developer", "Mobile", r"android|kotlin"),
    ("iOS Developer", "Mobile", r"\bios\b|swift|iphone"),
    ("Flutter / React Native Developer", "Mobile",
     r"flutter|react native|mobile app|mobile developer|hybrid app|xamarin|ionic"),
    # ---- web
    ("Full Stack Developer", "Web Development",
     r"full ?stack|mern|mean stack|\bmevn\b"),
    ("Frontend Developer", "Web Development",
     r"front ?end|\bui developer|react|angular|vue|next\.?js|javascript developer|"
     r"web designer|html"),
    ("WordPress / PHP Developer", "Web Development",
     r"\bphp\b|laravel|codeigniter|wordpress|magento|shopify|drupal|symfony|web developer"),
    ("Backend Developer", "Web Development",
     r"back ?end|node\.?js|nodejs|golang|\bgo developer|ruby|rails|api developer"),
    # ---- language-specific developers
    ("Java Developer", "Software Development", r"\bjava\b|j2ee|spring boot|springboot"),
    ("Python Developer", "Software Development", r"python|django|flask|fastapi"),
    (".NET Developer", "Software Development", r"\.net|dot ?net|c#|asp"),
    ("C / C++ / Embedded Engineer", "Software Development",
     r"c\+\+|\bembedded|firmware|\bvlsi\b|\brtos\b|device driver|\bc developer"),
    ("Game Developer", "Software Development", r"\bgame|unity|unreal"),
    ("Blockchain Developer", "Software Development", r"blockchain|web3|solidity|smart contract"),
    ("Solutions Architect", "Software Development",
     r"architect|tech(?:nical)? lead|team lead|principal engineer|staff engineer"),
    # ---- broad software (last)
    ("Software Engineer", "Software Development",
     r"software|developer|programmer|\bsde\b|application (?:developer|engineer|lead|designer)|"
     r"engineer - |^engineers?$|^senior engineer$|^lead engineer$|engineer i+$|"
     r"member of technical staff|\bmts\b|coding|integration engineer"),
]

_COMPILED = [(role, fam, re.compile(rx)) for role, fam, rx in RULES]
ROLE_FAMILY = {role: fam for role, fam, _ in RULES}

# titles that look technical but are not IT roles (sales of software, teaching, etc.)
_EXCLUDE = re.compile(r"\bsales\b|business development|counsel|recruit|\bhr\b|teacher|trainer|"
                      r"faculty|tutor|marketing|accountant|telecaller|bpo|voice process|"
                      r"customer care|intern(?:ship)?\b.*sales")


def role_of(title: str) -> str | None:
    t = str(title or "").lower().strip()
    if not t or _EXCLUDE.search(t):
        return None
    for role, _fam, rx in _COMPILED:
        if rx.search(t):
            return role
    return None


def seniority_of(title: str) -> str:
    t = str(title or "").lower()
    if re.search(r"\b(intern|trainee|fresher|graduate)\b", t):
        return "Entry"
    if re.search(r"\b(principal|staff|architect|head|director|vp|chief|distinguished)\b", t):
        return "Principal / Architect"
    if re.search(r"\b(lead|manager)\b", t):
        return "Lead"
    if re.search(r"\b(senior|sr\.?|iii|ii\b)", t):
        return "Senior"
    return "Mid"
