"""Skill vocabulary and skill extraction from free text (resumes, job descriptions).

The vocabulary is the skill list of the `lukebarousse/data_jobs` dataset (252 skills in
785k job postings). Duplicates are merged ("mongo" -> "mongodb") and a few entries that
cannot be detected reliably in text are dropped ("unify", "wire", "gtx", ...).

Many skill names are also ordinary English words ("R", "Go", "Word", "Chef", "Swift").
Each skill therefore has a matching mode:

* ``ci``  - case-insensitive whole-word match (safe names: "PostgreSQL", "scikit-learn")
* ``cs``  - case-sensitive whole-word match ("Excel" the tool, not "excel at")
* ``ctx`` - case-sensitive AND confirmed by context: another clear tech skill or a word such
            as "programming" / "language" within a short window. "R" in "R, Python, SQL"
            counts; "R" in "Building R" does not.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass

# canonical name: (display name, category, mode, extra patterns)
# Extra patterns are regex fragments; the canonical/display names are always tried too
# (except where noted with a leading "!" that means "only the extra patterns").
_V: dict[str, tuple[str, str, str, list[str]]] = {
    # ------------------------------------------------------------- programming
    "sql": ("SQL", "programming", "cs", [r"[Ss][Qq][Ll]"]),
    "python": ("Python", "programming", "ci", []),
    "r": ("R", "programming", "ctx", [r"RStudio", r"R Studio", r"R programming", r"R language",
                                      r"R Shiny", r"\bin R\b", r"\busing R\b"]),
    "java": ("Java", "programming", "cs", [r"JAVA"]),
    "sas": ("SAS", "programming", "cs", []),
    "scala": ("Scala", "programming", "cs", []),
    "nosql": ("NoSQL", "programming", "ci", [r"no-sql", r"no sql"]),
    "go": ("Go", "programming", "ctx", [r"[Gg]olang", r"Go programming", r"Go language"]),
    "mongodb": ("MongoDB", "databases", "ci", [r"mongo"]),
    "javascript": ("JavaScript", "programming", "ci",
                   [r"\bJS\b", r"ECMAScript", r"Java ?Script(?:s|ing)?"]),
    "c++": ("C++", "programming", "ci", [r"cpp", r"C plus plus"]),
    "shell": ("Shell scripting", "programming", "ci",
              [r"!", r"shell script(?:ing|s)?", r"unix shell", r"shell programming"]),
    "c#": ("C#", "programming", "ci", [r"c sharp", r"csharp"]),
    "c": ("C", "programming", "ctx", [r"C programming", r"C language", r"ANSI C", r"\bin C\b"]),
    "vba": ("VBA", "programming", "ci", []),
    "matlab": ("MATLAB", "programming", "ci", []),
    "bash": ("Bash", "programming", "cs", [r"BASH", r"bash script"]),
    "t-sql": ("T-SQL", "programming", "ci", [r"TSQL", r"Transact-SQL"]),
    "html": ("HTML", "programming", "ci", [r"HTML5"]),
    "powershell": ("PowerShell", "programming", "ci", []),
    "css": ("CSS", "programming", "ci", [r"CSS3"]),
    "typescript": ("TypeScript", "programming", "ci", []),
    "perl": ("Perl", "programming", "cs", [r"PERL"]),
    "php": ("PHP", "programming", "ci", []),
    "crystal": ("Crystal Reports", "analyst_tools", "ci", [r"!", r"crystal reports?"]),
    "julia": ("Julia", "programming", "ctx", [r"Julia language", r"Julia programming"]),
    "kotlin": ("Kotlin", "programming", "ci", []),
    "visual basic": ("Visual Basic", "programming", "ci", [r"VB6", r"visualbasic"]),
    "rust": ("Rust", "programming", "ctx", [r"Rust programming", r"Rust language"]),
    "assembly": ("Assembly language", "programming", "ci",
                 [r"!", r"assembly language", r"x86 assembly", r"ARM assembly", r"assembler"]),
    "swift": ("Swift", "programming", "ctx", [r"Swift programming", r"SwiftUI"]),
    "groovy": ("Groovy", "programming", "cs", []),
    "vb.net": ("VB.NET", "programming", "ci", []),
    "solidity": ("Solidity", "programming", "cs", []),
    "sass": ("Sass", "programming", "ctx", [r"SCSS"]),
    "cobol": ("COBOL", "programming", "ci", []),
    "elixir": ("Elixir", "programming", "ctx", []),
    "clojure": ("Clojure", "programming", "ci", []),
    "fortran": ("Fortran", "programming", "ci", []),
    "haskell": ("Haskell", "programming", "cs", []),
    "dart": ("Dart", "programming", "ctx", []),
    "lua": ("Lua", "programming", "cs", []),
    "objective-c": ("Objective-C", "programming", "ci", [r"Objective C", r"ObjC"]),
    "f#": ("F#", "programming", "cs", []),
    "erlang": ("Erlang", "programming", "cs", []),
    "delphi": ("Delphi", "programming", "ctx", []),
    "lisp": ("Lisp", "programming", "ctx", [r"LISP", r"Common Lisp"]),
    "pascal": ("Pascal", "programming", "ctx", []),
    "ocaml": ("OCaml", "programming", "ci", []),
    # ------------------------------------------------------------- cloud
    "aws": ("AWS", "cloud", "cs", [r"Amazon Web Services"]),
    "azure": ("Azure", "cloud", "cs", [r"AZURE"]),
    "snowflake": ("Snowflake", "cloud", "cs", []),
    "databricks": ("Databricks", "cloud", "ci", []),
    "gcp": ("GCP", "cloud", "cs", [r"Google Cloud(?: Platform)?"]),
    "oracle": ("Oracle", "cloud", "cs", [r"ORACLE"]),
    "redshift": ("Redshift", "cloud", "ci", []),
    "bigquery": ("BigQuery", "cloud", "ci", [r"Big Query"]),
    "aurora": ("Amazon Aurora", "cloud", "ci", [r"!", r"Amazon Aurora", r"AWS Aurora",
                                                r"Aurora (?:MySQL|PostgreSQL|DB)"]),
    "vmware": ("VMware", "cloud", "ci", []),
    "ibm cloud": ("IBM Cloud", "cloud", "ci", []),
    "watson": ("IBM Watson", "cloud", "ci", [r"!", r"IBM Watson"]),
    "openstack": ("OpenStack", "cloud", "ci", []),
    "digitalocean": ("DigitalOcean", "cloud", "ci", [r"Digital Ocean"]),
    "heroku": ("Heroku", "cloud", "ci", []),
    # ------------------------------------------------------------- analyst tools
    "tableau": ("Tableau", "analyst_tools", "ci", []),
    "excel": ("Excel", "analyst_tools", "cs", [r"EXCEL", r"MS-?Excel", r"Microsoft Excel"]),
    "power bi": ("Power BI", "analyst_tools", "ci", [r"PowerBI", r"Power-BI"]),
    "word": ("MS Word", "analyst_tools", "ctx", [r"!", r"MS[- ]?Word", r"Microsoft Word", r"Word"]),
    "sap": ("SAP", "analyst_tools", "cs", []),
    "powerpoint": ("PowerPoint", "analyst_tools", "ci", [r"Power Point"]),
    "looker": ("Looker", "analyst_tools", "cs", []),
    "ssis": ("SSIS", "analyst_tools", "cs", []),
    "qlik": ("Qlik", "analyst_tools", "ci", [r"QlikView", r"Qlik Sense"]),
    "alteryx": ("Alteryx", "analyst_tools", "ci", []),
    "spss": ("SPSS", "analyst_tools", "ci", []),
    "ssrs": ("SSRS", "analyst_tools", "cs", []),
    "dax": ("DAX", "analyst_tools", "cs", []),
    "outlook": ("Outlook", "analyst_tools", "ci", [r"!", r"MS Outlook", r"Microsoft Outlook"]),
    "sharepoint": ("SharePoint", "analyst_tools", "ci", [r"Share Point"]),
    "sheets": ("Google Sheets", "analyst_tools", "ci", [r"!", r"Google Sheets"]),
    "cognos": ("Cognos", "analyst_tools", "ci", []),
    "microstrategy": ("MicroStrategy", "analyst_tools", "ci", []),
    "visio": ("Visio", "analyst_tools", "ci", []),
    "splunk": ("Splunk", "analyst_tools", "ci", []),
    "spreadsheet": ("Spreadsheets", "analyst_tools", "ci", [r"spreadsheets?"]),
    "ms access": ("MS Access", "analyst_tools", "ci", [r"!", r"MS[- ]?Access", r"Microsoft Access",
                                                       r"msaccess"]),
    "datarobot": ("DataRobot", "analyst_tools", "ci", []),
    # ------------------------------------------------------------- libraries / frameworks
    "spark": ("Spark", "libraries", "ctx", [r"Apache Spark", r"Spark SQL", r"Spark Streaming"]),
    "hadoop": ("Hadoop", "libraries", "ci", []),
    "kafka": ("Kafka", "libraries", "ci", []),
    "airflow": ("Airflow", "libraries", "cs", [r"Apache Airflow"]),
    "tensorflow": ("TensorFlow", "libraries", "ci", [r"Tensor Flow"]),
    "pyspark": ("PySpark", "libraries", "ci", []),
    "pandas": ("pandas", "libraries", "ci", []),
    "pytorch": ("PyTorch", "libraries", "ci", []),
    "numpy": ("NumPy", "libraries", "ci", []),
    "scikit-learn": ("scikit-learn", "libraries", "ci", [r"sklearn", r"scikit learn", r"scikit"]),
    "keras": ("Keras", "libraries", "ci", []),
    "jupyter": ("Jupyter", "libraries", "ci", []),
    "react": ("React", "webframeworks", "cs", [r"React\.?js", r"ReactJS"]),
    "matplotlib": ("Matplotlib", "libraries", "ci", []),
    "spring": ("Spring", "libraries", "ci", [r"!", r"Spring Boot", r"Spring Framework",
                                            r"Spring MVC", r"SpringBoot"]),
    "gdpr": ("GDPR", "libraries", "cs", []),
    "plotly": ("Plotly", "libraries", "ci", []),
    "seaborn": ("Seaborn", "libraries", "ci", []),
    "graphql": ("GraphQL", "libraries", "ci", []),
    "nltk": ("NLTK", "libraries", "ci", []),
    "selenium": ("Selenium", "libraries", "cs", [r"Selenium WebDriver"]),
    "opencv": ("OpenCV", "libraries", "ci", []),
    "ggplot2": ("ggplot2", "libraries", "ci", [r"ggplot"]),
    "mxnet": ("MXNet", "libraries", "ci", []),
    "hugging face": ("Hugging Face", "libraries", "ci", [r"HuggingFace"]),
    "theano": ("Theano", "libraries", "ci", []),
    "tidyverse": ("tidyverse", "libraries", "ci", []),
    "rshiny": ("R Shiny", "libraries", "ci", [r"!", r"R ?Shiny"]),
    "dplyr": ("dplyr", "libraries", "ci", []),
    "flutter": ("Flutter", "libraries", "cs", []),
    "qt": ("Qt", "libraries", "ctx", []),
    "ionic": ("Ionic", "libraries", "ctx", []),
    "cordova": ("Cordova", "libraries", "ci", []),
    "xamarin": ("Xamarin", "libraries", "ci", []),
    # ------------------------------------------------------------- devops / other
    "git": ("Git", "other", "ci", []),
    "docker": ("Docker", "other", "ci", []),
    "kubernetes": ("Kubernetes", "other", "ci", [r"\bK8s\b"]),
    "flow": ("Power Automate", "other", "ci", [r"!", r"Power Automate", r"Microsoft Flow"]),
    "terraform": ("Terraform", "other", "ci", []),
    "github": ("GitHub", "other", "ci", []),
    "jenkins": ("Jenkins", "other", "cs", []),
    "gitlab": ("GitLab", "other", "ci", []),
    "ansible": ("Ansible", "other", "ci", []),
    "bitbucket": ("Bitbucket", "other", "ci", []),
    "chef": ("Chef", "other", "ctx", []),
    "atlassian": ("Atlassian", "other", "ci", []),
    "puppet": ("Puppet", "other", "ctx", []),
    "unity": ("Unity", "other", "ctx", [r"Unity3D", r"Unity 3D"]),
    "svn": ("SVN", "other", "cs", [r"Subversion"]),
    "pulumi": ("Pulumi", "other", "ci", []),
    "npm": ("npm", "other", "ci", []),
    "unreal": ("Unreal Engine", "other", "ci", [r"!", r"Unreal Engine"]),
    # ------------------------------------------------------------- databases
    "sql server": ("SQL Server", "databases", "ci", [r"MS SQL", r"MSSQL", r"sqlserver"]),
    "mysql": ("MySQL", "databases", "ci", []),
    "postgresql": ("PostgreSQL", "databases", "ci", [r"Postgres"]),
    "cassandra": ("Cassandra", "databases", "cs", []),
    "elasticsearch": ("Elasticsearch", "databases", "ci", [r"Elastic Search"]),
    "dynamodb": ("DynamoDB", "databases", "ci", []),
    "redis": ("Redis", "databases", "ci", []),
    "db2": ("DB2", "databases", "ci", []),
    "neo4j": ("Neo4j", "databases", "ci", []),
    "firebase": ("Firebase", "databases", "ci", []),
    "mariadb": ("MariaDB", "databases", "ci", []),
    "couchbase": ("Couchbase", "databases", "ci", []),
    "sqlite": ("SQLite", "databases", "ci", []),
    "firestore": ("Firestore", "databases", "ci", []),
    "couchdb": ("CouchDB", "databases", "ci", []),
    # ------------------------------------------------------------- operating systems
    "linux": ("Linux", "os", "ci", []),
    "windows": ("Windows", "os", "cs", [r"Windows Server"]),
    "unix": ("Unix", "os", "ci", []),
    "ubuntu": ("Ubuntu", "os", "ci", []),
    "redhat": ("Red Hat", "os", "ci", [r"RHEL"]),
    "macos": ("macOS", "os", "ci", [r"Mac OS"]),
    "centos": ("CentOS", "os", "ci", []),
    "debian": ("Debian", "os", "ci", []),
    # ------------------------------------------------------------- collaboration
    "jira": ("Jira", "async", "ci", []),
    "confluence": ("Confluence", "async", "cs", []),
    "notion": ("Notion", "async", "ctx", []),
    "planner": ("Microsoft Planner", "async", "ci", [r"!", r"MS Planner", r"Microsoft Planner"]),
    "smartsheet": ("Smartsheet", "async", "ci", []),
    "trello": ("Trello", "async", "ci", []),
    "asana": ("Asana", "async", "cs", []),
    "airtable": ("Airtable", "async", "ci", []),
    "monday.com": ("monday.com", "async", "ci", []),
    "clickup": ("ClickUp", "async", "ci", []),
    "workfront": ("Workfront", "async", "ci", []),
    "wrike": ("Wrike", "async", "ci", []),
    "slack": ("Slack", "sync", "cs", []),
    "zoom": ("Zoom", "sync", "cs", []),
    "microsoft teams": ("Microsoft Teams", "sync", "ci", [r"MS Teams"]),
    "webex": ("Webex", "sync", "ci", []),
    "twilio": ("Twilio", "sync", "ci", []),
    # ------------------------------------------------------------- web frameworks
    "ruby": ("Ruby", "webframeworks", "ctx", []),
    "express": ("Express.js", "webframeworks", "ci", [r"!", r"Express\.?js", r"ExpressJS"]),
    "angular": ("Angular", "webframeworks", "cs", [r"AngularJS", r"Angular\.js"]),
    "flask": ("Flask", "webframeworks", "cs", []),
    "django": ("Django", "webframeworks", "ci", []),
    "node.js": ("Node.js", "webframeworks", "ci", [r"!", r"Node\.?js", r"NodeJS"]),
    "vue": ("Vue.js", "webframeworks", "cs", [r"Vue\.?js", r"VueJS"]),
    "fastapi": ("FastAPI", "webframeworks", "ci", []),
    "jquery": ("jQuery", "webframeworks", "ci", []),
    "asp.net": ("ASP.NET", "webframeworks", "ci", []),
    "ruby on rails": ("Ruby on Rails", "webframeworks", "ci", [r"Rails"]),
    "laravel": ("Laravel", "webframeworks", "ci", []),
    "next.js": ("Next.js", "webframeworks", "ci", [r"!", r"Next\.js", r"NextJS"]),
    "drupal": ("Drupal", "webframeworks", "ci", []),
    "asp.net core": ("ASP.NET Core", "webframeworks", "ci", []),
    "symfony": ("Symfony", "webframeworks", "ci", []),
    "svelte": ("Svelte", "webframeworks", "ci", []),
    "blazor": ("Blazor", "webframeworks", "ci", []),
}

# dataset spellings that are merged into one canonical skill
ALIASES = {"mongo": "mongodb", "golang": "go", "no-sql": "nosql", "powerbi": "power bi",
           "msaccess": "ms access", "sqlserver": "sql server", "react.js": "react",
           "vue.js": "vue", "node": "node.js", "angular.js": "angular",
           "huggingface": "hugging face", "visualbasic": "visual basic",
           "asp.netcore": "asp.net core", "rubyon rails": "ruby on rails"}

# words that show the surrounding text is about technology (used for "ctx" skills)
_TECH_WORDS = re.compile(
    r"\b(programming|programmer|language|languages|developer|development|coding|code|"
    r"scripting|software|framework|frameworks|libraries|library|stack|tools|technologies|"
    r"technical skills|skills|devops|configuration management|statistical|engine|ios|"
    r"android|mobile app|automation|administration|excel|tool)\b", re.I)
# for "ctx" skills: the bare words that need context; any other match is explicit
_AMBIGUOUS = {"r": {"R"}, "c": {"C"}, "go": {"Go"}, "julia": {"Julia"}, "rust": {"Rust"},
              "swift": {"Swift"}, "sass": {"Sass"}, "elixir": {"Elixir"}, "dart": {"Dart"},
              "delphi": {"Delphi"}, "lisp": {"Lisp", "LISP"}, "pascal": {"Pascal"},
              "qt": {"Qt"}, "ionic": {"Ionic"}, "chef": {"Chef"}, "puppet": {"Puppet"},
              "unity": {"Unity"}, "notion": {"Notion"}, "ruby": {"Ruby"},
              "spark": {"Spark"}, "word": {"Word"}}
_WINDOW = 70  # characters around a "ctx" candidate that are checked for evidence


@dataclass(frozen=True)
class Skill:
    key: str
    name: str
    category: str
    mode: str


SKILLS: dict[str, Skill] = {k: Skill(k, v[0], v[1], v[2]) for k, v in _V.items()}
CATEGORY_NAMES = {"programming": "Programming", "cloud": "Cloud & data platforms",
                  "analyst_tools": "Analyst tools", "libraries": "Libraries & frameworks",
                  "other": "DevOps & tools", "databases": "Databases", "os": "Operating systems",
                  "async": "Project tools", "sync": "Communication",
                  "webframeworks": "Web frameworks"}


def canonical(name: str) -> str | None:
    """Dataset spelling -> canonical key (None for dropped / unknown skills)."""
    n = str(name).strip().lower()
    n = ALIASES.get(n, n)
    return n if n in SKILLS else None


def _bounded(fragment: str) -> str:
    # whole "word" for names with symbols such as C++, C#, .NET, node.js
    return rf"(?<![\w+#.-]){fragment}(?![\w+#]|\.\w)"


def _compile() -> dict[str, tuple[re.Pattern, str]]:
    out = {}
    for key, (name, _cat, mode, extra) in _V.items():
        only_extra = bool(extra) and extra[0] == "!"
        frags = [e for e in extra if e != "!"]
        if not only_extra:
            # case-sensitive skills use only their proper spelling ("Excel", never "excel")
            base = [re.escape(key), re.escape(name)] if mode == "ci" else [re.escape(name)]
            frags = [*base, *frags]
        frags = sorted(set(frags), key=len, reverse=True)  # longest first
        flags = re.I if mode == "ci" else 0
        out[key] = (re.compile("|".join(_bounded(f) for f in frags), flags), mode)
    return out


_PATTERNS = _compile()
_NOISE_AFTER = {
    # characters/words right after a ctx candidate that make it NOT the skill
    "r": re.compile(r"^(?:&|\.\s?[A-Z]|'s|\s?&\s?D)"),
    "c": re.compile(r"^(?:\+\+|#|&|\.\s?[A-Z]|-\w|'s|\s(?:level|suite|corp))", re.I),
}


def _strong_hits(text: str) -> list[tuple[int, int, str]]:
    hits = []
    for key, (pat, mode) in _PATTERNS.items():
        if mode == "ctx":
            continue
        for m in pat.finditer(text):
            hits.append((m.start(), m.end(), key))
    return hits


def extract(text: str) -> list[str]:
    """Canonical skill keys found in `text`, in order of first appearance."""
    if not text:
        return []
    text = str(text)
    hits = _strong_hits(text)
    strong_pos = [s for s, _, _ in hits]
    for key, (pat, mode) in _PATTERNS.items():
        if mode != "ctx":
            continue
        bare = _AMBIGUOUS.get(key, {_V[key][0]})
        for m in pat.finditer(text):
            s, e = m.start(), m.end()
            matched = m.group(0)
            if key in _NOISE_AFTER and _NOISE_AFTER[key].match(text[e:e + 6]):
                continue
            if text[max(0, s - 1):s] in ("&", ".") or re.match(r"-[A-Za-z]", text[e:e + 2]):
                continue  # "R&R", "P.R.", "Go-to-market"
            # explicit forms such as "RStudio" or "Golang" need no further evidence
            if matched not in bare:
                hits.append((s, e, key))
                continue
            near = any(abs(p - s) <= _WINDOW for p in strong_pos)
            if near or _TECH_WORDS.search(text[max(0, s - _WINDOW): e + _WINDOW]):
                hits.append((s, e, key))
    # drop a hit that sits inside a longer one ("SQL" inside "MS SQL Server")
    hits = [h for h in hits
            if not any(o[0] <= h[0] and h[1] <= o[1] and (o[1] - o[0]) > (h[1] - h[0])
                       for o in hits)]
    seen, out = set(), []
    for _, _, key in sorted(hits):
        if key not in seen:
            seen.add(key)
            out.append(key)
    return out


def names(keys: Iterable[str]) -> list[str]:
    return [SKILLS[k].name for k in keys if k in SKILLS]
