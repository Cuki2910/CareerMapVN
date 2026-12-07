"""Data-skill definitions shared by the skills notebooks.

Copied from skills_by_category.ipynb (sections 3-6: tokenizing, seed dictionary and the accepted
expansion). If you change the rules there, change them here too, or import this module there.
"""
import re
import unicodedata

import pandas as pd

# --- Split free-text skill entries into tokens -------------------------------------------
FILLER_PREFIX = re.compile(
    r'^(?:(?:có\s+)?kinh nghiệm(?:\s+(?:sử dụng|làm việc với|với|về|trong))?'
    r'|kỹ năng|thành thạo|sử dụng(?:\s+(?:tốt|thành thạo|được|các))?'
    r'|kiến thức(?:\s+(?:cơ bản\s+)?về)?|hiểu biết(?:\s+về)?|am hiểu(?:\s+về)?'
    r'|khả năng|biết|cơ bản về)\s+')
FILLER_SUFFIX = re.compile(r'\s+(?:cơ bản|thành thạo|nâng cao|tốt)$')
SLASH = re.compile(r'(?<=\w{4})/|/(?=\w{4})')  # split '/' unless both sides are short
SPLIT = re.compile(r'[,;()\[\]]')
STRIP = ' .-:•*+&'


def tokenize(skill):
    s = unicodedata.normalize('NFC', str(skill)).lower()
    s = SLASH.sub(',', s)
    tokens = []
    for part in SPLIT.split(s):
        t = re.sub(r'\s+', ' ', part).strip(STRIP)
        previous = None
        while previous != t:  # filler words can be stacked
            previous = t
            t = FILLER_PREFIX.sub('', t)
            t = FILLER_SUFFIX.sub('', t).strip(STRIP)
        if t:
            tokens.append(t)
    return tokens


# --- Seed dictionary ---------------------------------------------------------------------
DATA_WORDS = r'\bdữ liệu\b|\bsố liệu\b|\bdata\b|\bthống kê\b'

EXCLUDED = {
    'data entry':       r'\bnhập (?:liệu|dữ liệu|số liệu)\b|data entry',
    'office suite':     r'tin học văn phòng|vi tính văn phòng|microsoft office|\bms office\b|^office$',
    'not a data skill': r'data structures?|cấu trúc dữ liệu|spring data|data cent(?:er|re)'
                        r'|data khách hàng|tìm kiếm data|\bthống kê (?:khối lượng|chỉ số)',
    'domain analysis':  rf'^(?!.*(?:{DATA_WORDS})).*\bphân tích\b',
}
CORE = {
    'sql & databases':    r'sql|cơ sở dữ liệu|database|\bmongo|data ?warehouse|kho dữ liệu|data ?lake',
    'python / r':         r'\bpython\b|^r$|\brstudio\b|\br programming\b|ngôn ngữ r\b',
    'bi & visualisation': r'power ?bi|tableau|looker|data ?studio|qlik|metabase|superset'
                          r'|^bi$|\bbi tools?\b|công cụ bi|\b(?:oracle|crm/)\s?bi\b'
                          r'|data visuali[sz]ation|trực quan hóa dữ liệu|trực quan hoá dữ liệu',
    'data handling (vi)': r'\bdữ liệu\b|\bsố liệu\b',
    'data handling (en)': r'\bdata\b',
    'data engineering':   r'\betl\b|spark|hadoop|databricks|bigquery|snowflake|airflow|redshift',
    'statistics':         r'\bthống kê\b|statistic|\bspss\b|\bstata\b|eviews|\bsas\b',
    'machine learning':   r'machine learning|deep learning|(?<!khoa )học máy|\bai ?/ ?ml\b'
                          r'|pandas|numpy|scikit|sklearn|tensorflow|pytorch',
}
ADJACENT = {
    'spreadsheets':  r'\bexcel\b|google sheets?|spreadsheet|pivot|\bvba\b|bảng tính',
    'web analytics': r'google analytics|^ga4?$|\bga4\b|google tag manager|\bgtm\b|search console'
                     r'|hotjar|mixpanel|adobe analytics',
}

# --- Accepted expansion (review decisions in skills_by_category.ipynb, section 6) ---------
EXPANSION_CORE = {
    'sql & databases (expansion)':  r'postgres|mariadb|\bredis\b|elasticsearch',
    'data engineering (expansion)': r'\bkafka\b',
    'statistics (expansion)':       r'\ba ?/ ?b testing\b',
    'data prep (expansion)':        r'power query',
}
EXPANSION_ADJACENT = {
    'spreadsheets (expansion)':  r'^(?:gg |google )?sheets?$|\bgg sheets?\b',
    'web analytics (expansion)': r'\banalytics\b|google console',
}


def compile_rules(core, adjacent, excluded):
    order = [('excluded', excluded), ('core', core), ('adjacent', adjacent)]
    return [(tier, group, re.compile(pattern)) for tier, d in order for group, pattern in d.items()]


RULES = compile_rules({**CORE, **EXPANSION_CORE}, {**ADJACENT, **EXPANSION_ADJACENT}, EXCLUDED)


def label_tokens(tokens, rules=RULES):
    """One row per unique token: its tier (excluded/core/adjacent/unlabelled) and rule group."""
    def label(token):
        for tier, group, rx in rules:
            if rx.search(token):
                return tier, group
        return 'unlabelled', None
    tokens = pd.Series(pd.unique(pd.Series(tokens)))
    return pd.DataFrame(tokens.map(label).tolist(), index=tokens, columns=['tier', 'group'])
