"""Phase 4: skills taxonomies per track. canonical -> [aliases]. Extend freely.

Two tracks are supported:
  - "btech"  -> SKILLS_BTECH  (engineering / software / tech)
  - "mba"    -> SKILLS_MBA     (management / business / finance / marketing ...)

`get_taxonomy(track)` returns the right dict; `ALL_SKILLS` is the merged union
(used for the shared spaCy entity-ruler and the grammar whitelist so a skill from
*either* track is always recognised, while per-track scoring only counts the skills
that belong to the chosen track).
"""

# ======================================================================
# B.Tech / engineering track
# ======================================================================
SKILLS_BTECH = {
    # languages  (bare "C" and "R" deliberately omitted — single letters match everything)
    "python": ["py"], "java": [], "javascript": ["js"], "typescript": ["ts"],
    "problem solving": ["problem-solving"],
    "c++": ["cpp"], "c#": ["c sharp", "csharp"], "go": ["golang"], "rust": [],
    "ruby": [], "php": [], "kotlin": [], "swift": [], "sql": [],
    # web
    "html": ["html5"], "css": ["css3"], "react": ["react.js", "reactjs"],
    "angular": [], "vue": ["vue.js", "vuejs"], "node.js": ["node", "nodejs"],
    "express": ["express.js", "expressjs"], "mongodb": ["mongo"],
    "mern stack": ["mern"], "rest api": ["rest", "restful"], "django": [],
    "flask": [], "spring": ["spring boot"], "bootstrap": [], "tailwind": ["tailwind css"],
    "next.js": ["nextjs"],
    # data / ml
    "pandas": [], "numpy": [], "machine learning": ["ml"], "deep learning": ["dl"],
    "nlp": ["natural language processing"], "tensorflow": [], "pytorch": [],
    "scikit-learn": ["sklearn"], "data analysis": [], "data science": [],
    "matplotlib": [], "power bi": ["powerbi"], "tableau": [], "excel": [],
    # tools / infra
    "git": [], "github": [], "gitlab": [], "docker": [], "kubernetes": ["k8s"],
    "aws": ["amazon web services"], "azure": [], "gcp": ["google cloud"],
    "linux": [], "jupyter": [], "postman": [], "vs code": ["vscode"], "firebase": [],
    # mobile
    "android": [], "android development": ["android dev"], "flutter": [],
    "react native": [],
    # cs / soft
    "data structures": ["dsa", "data structures and algorithms"], "algorithms": [],
    "oop": ["object oriented programming"], "communication": [],
    "teamwork": [], "leadership": [],
}

# ======================================================================
# MBA / management track
# ======================================================================
SKILLS_MBA = {
    # ---- Finance & Accounting ----
    "financial modeling": ["financial modelling", "fin modeling"],
    "valuation": ["company valuation", "business valuation"],
    "dcf": ["discounted cash flow"],
    "financial analysis": ["finance analysis"],
    "financial planning and analysis": ["fp&a", "fpna", "fpanda"],
    "corporate finance": [],
    "investment banking": ["ib"],
    "equity research": [],
    "portfolio management": [],
    "wealth management": [],
    "asset management": [],
    "risk management": ["risk analysis", "risk assessment"],
    "mergers and acquisitions": ["m&a", "mergers & acquisitions", "m and a"],
    "due diligence": [],
    "private equity": ["pe"],
    "venture capital": ["vc"],
    "financial accounting": ["accounting"],
    "management accounting": ["cost accounting", "managerial accounting"],
    "taxation": ["direct tax", "indirect tax", "gst", "income tax"],
    "auditing": ["internal audit", "statutory audit", "audit"],
    "budgeting": ["budget management", "budget planning"],
    "forecasting": ["financial forecasting"],
    "working capital management": ["working capital"],
    "capital budgeting": [],
    "ratio analysis": [],
    "financial statement analysis": ["financial statements"],
    "cash flow management": ["cash flow analysis", "cash flow"],
    "treasury management": ["treasury"],
    "credit analysis": ["credit appraisal", "credit risk"],
    "fixed income": [],
    "derivatives": ["futures and options"],
    "capital markets": [],
    "fundraising": ["fund raising", "capital raising"],
    "leveraged buyout": ["lbo"],
    "initial public offering": ["ipo"],
    "financial reporting": [],
    "fintech": ["financial technology"],
    # ---- Marketing & Sales ----
    "marketing strategy": ["marketing"],
    "brand management": ["branding", "brand strategy", "brand building"],
    "digital marketing": [],
    "search engine optimization": ["seo"],
    "search engine marketing": ["sem"],
    "social media marketing": ["smm", "social media"],
    "content marketing": ["content strategy"],
    "market research": ["marketing research"],
    "consumer behaviour": ["consumer behavior"],
    "product marketing": [],
    "go to market strategy": ["gtm", "go-to-market", "go to market"],
    "market segmentation": ["segmentation", "stp"],
    "marketing mix": ["4ps", "7ps"],
    "advertising": ["advertisement", "atl", "btl"],
    "public relations": ["pr"],
    "customer relationship management": ["crm"],
    "lead generation": ["lead gen"],
    "email marketing": [],
    "growth marketing": ["growth hacking"],
    "performance marketing": [],
    "google ads": ["adwords", "google adwords"],
    "meta ads": ["facebook ads", "instagram ads"],
    "google analytics": ["ga4"],
    "a/b testing": ["ab testing", "split testing"],
    "conversion rate optimization": ["cro"],
    "campaign management": ["campaign planning"],
    "sales": ["b2b sales", "b2c sales", "field sales"],
    "sales strategy": [],
    "channel sales": ["channel management"],
    "retail management": ["retail"],
    "customer acquisition": [],
    "customer retention": [],
    "pricing strategy": ["pricing"],
    # ---- Strategy & Consulting ----
    "business strategy": ["corporate strategy", "strategy"],
    "strategic planning": ["strategic management"],
    "competitive analysis": ["competitor analysis"],
    "market entry strategy": ["market entry"],
    "business development": ["bd", "biz dev"],
    "management consulting": ["consulting", "strategy consulting"],
    "swot analysis": ["swot"],
    "pestel analysis": ["pestle analysis", "pest analysis", "pestel", "pestle"],
    "porters five forces": ["porter's five forces", "five forces"],
    "bcg matrix": ["growth share matrix"],
    "value chain analysis": ["value chain"],
    "benchmarking": [],
    "business model canvas": ["business model"],
    "business planning": ["business plan"],
    "feasibility analysis": ["feasibility study"],
    "gap analysis": [],
    "cost benefit analysis": ["cost-benefit analysis"],
    # ---- Operations & Supply Chain ----
    "operations management": ["operations"],
    "supply chain management": ["supply chain", "scm"],
    "logistics": ["logistics management"],
    "procurement": ["sourcing", "strategic sourcing"],
    "inventory management": ["inventory control"],
    "vendor management": ["supplier management"],
    "lean": ["lean management"],
    "six sigma": ["6 sigma"],
    "lean six sigma": [],
    "kaizen": [],
    "total quality management": ["tqm"],
    "process improvement": ["process optimization", "process optimisation", "process excellence"],
    "demand planning": ["demand forecasting"],
    "production planning": [],
    "quality management": ["quality control", "quality assurance"],
    "capacity planning": [],
    "just in time": ["jit"],
    "project management": ["pmp"],
    "program management": ["programme management"],
    "agile": ["agile methodology"],
    "scrum": [],
    # ---- Business Analytics & Data ----
    "business analytics": ["business analysis"],
    "data analysis": ["data analytics"],
    "data visualization": ["data visualisation"],
    "excel": ["ms excel", "advanced excel", "microsoft excel"],
    "power bi": ["powerbi"],
    "tableau": [],
    "sql": [],
    "python": ["py"],
    "statistics": ["statistical analysis"],
    "predictive analytics": ["predictive modeling", "predictive modelling"],
    "vba": ["excel vba", "macros"],
    "pivot tables": ["pivot table"],
    "dashboarding": ["dashboards", "dashboard"],
    "market sizing": [],
    "kpi tracking": ["kpi", "kpis"],
    # ---- Human Resources ----
    "human resource management": ["human resources", "hrm", "hr"],
    "talent acquisition": ["recruitment", "recruiting", "hiring"],
    "talent management": [],
    "performance management": ["performance appraisal"],
    "organizational behaviour": ["organizational behavior", "ob", "organisational behaviour"],
    "compensation and benefits": ["c&b", "comp and ben"],
    "employee engagement": [],
    "learning and development": ["l&d", "training and development"],
    "hr analytics": [],
    "change management": [],
    "organizational development": ["organisational development"],
    "workforce planning": [],
    # ---- General Management / Leadership / Soft ----
    "general management": [],
    "leadership": ["team leadership"],
    "team management": ["people management", "team handling"],
    "stakeholder management": ["stakeholder engagement"],
    "cross functional collaboration": ["cross-functional", "cross functional"],
    "communication": ["business communication", "verbal communication", "written communication"],
    "presentation skills": ["presentations", "presentation"],
    "negotiation": ["negotiation skills"],
    "problem solving": ["problem-solving"],
    "critical thinking": [],
    "analytical skills": ["analytical thinking"],
    "decision making": ["decision-making"],
    "time management": [],
    "interpersonal skills": ["interpersonal"],
    "teamwork": ["collaboration"],
    "public speaking": [],
    "client management": ["client servicing", "client relationship"],
    "account management": ["key account management"],
    "profit and loss management": ["p&l management", "pnl", "p and l"],
    "entrepreneurship": ["entrepreneurial", "startup", "start-up"],
    "product management": ["product manager"],
    "product strategy": ["product roadmap", "roadmap"],
    "business communication": [],
    # ---- Tools / Software ----
    "powerpoint": ["ms powerpoint", "microsoft powerpoint", "ppt"],
    "ms office": ["microsoft office", "ms word", "microsoft word"],
    "sap": ["sap erp"],
    "erp": ["enterprise resource planning"],
    "salesforce": ["sfdc"],
    "jira": [],
    "hubspot": [],
    "zoho": ["zoho crm"],
    "tally": ["tally erp"],
    "quickbooks": [],
    "bloomberg terminal": ["bloomberg"],
    "stata": [],
    "spss": [],
    "sas": [],
    "looker": [],
    "qlik": ["qlikview", "qlik sense"],
    "canva": [],
    "mailchimp": [],
    "semrush": [],
}

# ----------------------------------------------------------------------
# Track registry + helpers
# ----------------------------------------------------------------------
TAXONOMIES = {
    "btech": SKILLS_BTECH,
    "mba": SKILLS_MBA,
}
DEFAULT_TRACK = "btech"


def normalize_track(track):
    """Map any user input to a known track key (defaults to btech)."""
    t = (track or "").strip().lower()
    return t if t in TAXONOMIES else DEFAULT_TRACK


def get_taxonomy(track):
    """Return the canonical->aliases dict for a track."""
    return TAXONOMIES[normalize_track(track)]


def _merge(*dicts):
    """Union several taxonomies; same canonical key merges its alias lists (deduped)."""
    out = {}
    for d in dicts:
        for canon, aliases in d.items():
            bucket = out.setdefault(canon, [])
            for a in aliases:
                if a not in bucket:
                    bucket.append(a)
    return out


# merged union across every track — used by the shared entity-ruler + grammar whitelist
ALL_SKILLS = _merge(SKILLS_BTECH, SKILLS_MBA)

# ----------------------------------------------------------------------
# Universal soft skills — present in BOTH tracks' worlds, so they are NOT
# domain differentiators. Content scoring counts these only as a small bonus;
# what actually separates a B.Tech resume from an MBA resume is the DOMAIN
# skills (React/Node/ML vs M&A/DCF/brand management). Canonical keys only.
# ----------------------------------------------------------------------
SOFT_SKILLS = {
    "communication", "business communication", "teamwork", "leadership",
    "team management", "problem solving", "critical thinking", "analytical skills",
    "decision making", "time management", "interpersonal skills",
    "presentation skills", "public speaking",
}


def domain_skills(track):
    """Track skills that actually signal the domain (soft/universal skills removed)."""
    return {c for c in TAXONOMIES[normalize_track(track)] if c not in SOFT_SKILLS}

# backwards-compatible default alias (older imports used `SKILLS`)
SKILLS = SKILLS_BTECH
