"""Derived job category and company industry for the CareerMapVN crawl.

The crawled CSV (data/CareerMapVN_jobs.csv) has an empty `category` column. This module adds
derived labels without changing that file:

- `job_category`: the job's function, in VietJobs' 16 categories, taken from the TopCV
  category pages each job was found on (crawl logs), with the job's own `job_category`
  text as tie-breaker. Unresolved ties are left empty.
- `industry`: what the employer does, from the "Ngành nghề" line in the company box of the
  saved TopCV page, mapped to a VSIC division and then to an industry group
  (scripts/industry_map.csv). When the page has no such line, the crawler's LLM `industry`
  text is used instead.

Usage (from a notebook in scripts/):
    from crawl_labels import load_jobs
    jobs = load_jobs()
"""
import ast
import csv
import glob
import hashlib
import json
import re
import unicodedata
from collections import defaultdict
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = ROOT / 'data/CareerMapVN_jobs.csv'
CRAWL_DIR = ROOT / 'data/continuous'
INDUSTRY_MAP_PATH = Path(__file__).resolve().parent / 'industry_map.csv'

# The 9 search pages the data-focused run started from (data/continuous/data_focus_*/launch.json)
DATA_SEARCH_PAGES = {
    'data-analyst', 'data-analyst-cr257cb261cl145', 'phan-tich-du-lieu-cr750cb751cl764',
    'data-analyst-cr92cb98cl145', 'data-science-cr257cb261', 'data-engineer-cr257cb261cl285',
    'data-scientist-cr257cb261cl286', 'business-intelligence-cr92cb98cl143',
    'artificial-intelligence-ai-cr257cb260',
}

# ---------------------------------------------------------------------------------------
# Job category: TopCV category codes -> VietJobs' 16 categories
# ---------------------------------------------------------------------------------------
KD = 'kinh_doanh_bán_hàng_chăm_sóc_khách_hàng'
SX = 'sản_xuất_lao_động_phổ_thông_cơ_khí'
MKT = 'marketing_truyền_thông_quảng_cáo_nội_dung'
TC = 'tài_chính_kế_toán_ngân_hàng_bảo_hiểm'
DL = 'du_lịch_nhà_hàng_khách_sạn_dịch_vụ'
TK = 'thiết_kế_nghệ_thuật_giải_trí_truyền_hình_báo_chí'
NS = 'nhân_sự_hành_chính_pháp_chế_tư_vấn'
XD = 'xây_dựng_kiến_trúc_bất_động_sản'
IT = 'công_nghệ_thông_tin_kỹ_thuật_số'
LOG = 'logistics_vận_tải_chuỗi_cung_ứng'
DIEN = 'kỹ_thuật_điện_điện_tử_viễn_thông'
GD = 'giáo_dục_đào_tạo_nghiên_cứu'
YTE = 'y_tế_dược_chăm_sóc_sức_khỏe_công_nghệ_sinh_học'
NGU = 'ngôn_ngữ_dịch_thuật'
KHAC = 'nhóm_nghề_khác'
NN = 'nông_nghiệp_năng_lượng_môi_trường'

# Top-level TopCV categories (cr codes, as in tim-viec-lam-...-cr392)
TOPCV_CATEGORY = {
    '1': KD,       # kinh-doanh-ban-hang
    '158': KD,     # cham-soc-khach-hang-customer-service-van-hanh
    '544': KD,     # ban-le-dich-vu-doi-song (mostly retail sales)
    '92': MKT,     # marketing-pr-quang-cao
    '177': NS,     # nhan-su-hanh-chinh-phap-che
    '1014': NS,    # luat
    '750': NS,     # tu-van-chuyen-mon
    '206': TC,     # tai-chinh-ngan-hang-bao-hiem
    '392': TC,     # ke-toan-kiem-toan-thue
    '257': IT,     # cong-nghe-thong-tin
    '333': XD,     # bat-dong-san
    '1080': XD,    # xay-dung
    '417': SX,     # san-xuat
    '1042': SX,    # lao-dong-pho-thong (subcategories below override this)
    '711': LOG,    # logistics-thu-mua-kho-van-tai
    '1010': LOG,   # tai-xe
    '612': TK,     # phim-va-truyen-hinh-bao-chi-xuat-ban
    '826': TK,     # thiet-ke
    '644': DIEN,   # dien-dien-tu-vien-thong
    '781': YTE,    # duoc-y-te-suc-khoe-cong-nghe-sinh-hoc
    '883': NN,     # nang-luong-moi-truong-nong-nghiep
    '477': GD,     # giao-duc-dao-tao
    '857': DL,     # nha-hang-khach-san-du-lich
    '1013': NGU,   # bien-phien-dich
    '899': KHAC,   # nhom-nghe-khac
}
# "Unskilled labour" (cr1042) mixes several functions, so its subcategories are mapped separately
TOPCV_SUBCATEGORY = {
    ('1042', '1053'): KD,   # tiep-thi-ban-hang (shop and supermarket sales, cashiers)
    ('1042', '1047'): LOG,  # kho-van-giao-hang
    ('1042', '1049'): LOG,  # tai-xe
    ('1042', '1048'): DL,   # nha-hang-dich-vu-an-uong
    ('1042', '1046'): DL,   # khach-san-dich-vu-cu-tru
    ('1042', '1052'): XD,   # tho-xay-dung
}

# Tie-breaker: keyword rules on the job's own `job_category` text (written by the crawler's LLM).
# Checked in order; the first rule whose category is one of the job's candidates wins.
TEXT_RULES = [
    (IT, r'\bit\b|phần mềm|software|developer|lập trình|công nghệ thông tin|\bdata\b|dữ liệu'
         r'|\bai\b|machine learning|business intelligence|\bbi\b|business analyst|phân tích nghiệp vụ'
         r'|tester|devops|an ninh mạng|bảo mật'),
    (NGU, r'biên dịch|phiên dịch|dịch thuật|translat|interpret'),
    (TC, r'kế toán|kiểm toán|thuế|tài chính|ngân hàng|bảo hiểm|chứng khoán|đầu tư|tín dụng'
         r'|finance|accounting|banking'),
    (KD, r'kinh doanh|bán hàng|\bsales?\b|bán lẻ|siêu thị|cửa hàng|thu ngân|khách hàng|customer'
         r'|telesale|tư vấn|tiếp thị|thương mại điện tử|e-commerce|vận hành chung'),
    (MKT, r'marketing|quảng cáo|truyền thông|\bpr\b|content|digital|\bseo\b|thương hiệu|brand'),
    (TK, r'thiết kế|design|đồ họa|đồ hoạ|graphic|video|dựng phim|nhiếp ảnh|báo chí|biên tập'
         r'|phim|truyền hình|nghệ thuật'),
    (DL, r'nhà hàng|khách sạn|du lịch|f&b|ẩm thực|bếp|phục vụ|pha chế|barista|buồng phòng'
         r'|lữ hành|\btour\b|spa|làm đẹp|thẩm mỹ'),
    (NS, r'nhân sự|tuyển dụng|hành chính|pháp chế|pháp lý|luật|văn phòng|thư ký|trợ lý|lễ tân'
         r'|\bhr\b|admin'),
    (LOG, r'logistic|vận tải|\bkho\b|kho vận|giao hàng|giao nhận|xuất nhập khẩu|thu mua|mua hàng'
          r'|chuỗi cung ứng|supply chain|tài xế|lái xe|shipper|purchas'),
    (XD, r'xây dựng|kiến trúc|bất động sản|công trình|nội thất|real estate|thi công'),
    (YTE, r'y tế|dược|bác sĩ|điều dưỡng|sức khỏe|sức khoẻ|nha khoa|phòng khám|bệnh viện'
          r'|sinh học|xét nghiệm'),
    (GD, r'giáo dục|đào tạo|giáo viên|giảng viên|gia sư|trợ giảng|education|teacher'),
    (NN, r'nông nghiệp|môi trường|năng lượng|thủy sản|thuỷ sản|chăn nuôi|trồng trọt|lâm nghiệp'),
    (DIEN, r'điện(?! thoại)|viễn thông|electric|electronic'),
    (SX, r'sản xuất|cơ khí|tự động hóa|tự động hoá|công nhân|vận hành máy|chất lượng|\bqc\b'
         r'|bảo trì|sửa chữa|kỹ thuật|may mặc|dệt|in ấn|lao động phổ thông|bảo vệ'),
]
_TEXT_RULES = [(label, re.compile(pattern)) for label, pattern in TEXT_RULES]

# Some niche TopCV pages (tattoo artist, car wash, key repair...) have few listings of their own and
# show the same general list of jobs instead. A page that shares at least FALLBACK_OVERLAP of its
# jobs with FALLBACK_MIN_PAGES or more other pages is treated as such a list and ignored.
FALLBACK_OVERLAP = 0.6
FALLBACK_MIN_PAGES = 5

# ---------------------------------------------------------------------------------------
# Industry: VSIC division -> industry group
# ---------------------------------------------------------------------------------------
TECH = 'Tech (programming & IT services)'
INDUSTRY_GROUPS = [  # (first division, last division, group)
    (1, 3, 'Agriculture, forestry & fishing'),
    (5, 9, 'Mining & quarrying'),
    (10, 33, 'Manufacturing'),
    (35, 39, 'Utilities, water & waste'),
    (41, 43, 'Construction'),
    (45, 47, 'Wholesale & retail trade'),
    (49, 53, 'Transport & storage'),
    (55, 56, 'Accommodation & food services'),
    (58, 61, 'Publishing, media & telecom'),
    (62, 63, TECH),
    (64, 66, 'Finance & insurance'),
    (68, 68, 'Real estate'),
    (69, 75, 'Professional, scientific & technical'),
    (77, 82, 'Administrative & support services'),
    (84, 84, 'Public administration'),
    (85, 85, 'Education'),
    (86, 88, 'Health & social work'),
    (90, 93, 'Arts, entertainment & recreation'),
    (94, 96, 'Other services'),
    (97, 99, 'Other'),
]


def _fold(text):
    return unicodedata.normalize('NFC', str(text or '')).lower().strip()


def industry_group(vsic_code, software_publishing_is_tech=True):
    """Map a VSIC code (2-digit division, or '582' for software publishing) to an industry group."""
    if not vsic_code:
        return None
    if vsic_code == '582' and software_publishing_is_tech:
        return TECH
    division = int(vsic_code[:2])
    return next((group for low, high, group in INDUSTRY_GROUPS if low <= division <= high), None)


def _job_id(url):
    match = re.search(r'(?:/|-j)(\d+)\.html$', url)
    return match.group(1) if match else url


def discovery_pages():
    """Job URL -> set of TopCV search pages (slug after 'tim-viec-lam-') it was listed on."""
    pages = defaultdict(set)
    for path in sorted((CRAWL_DIR / 'events').glob('*.jsonl')):
        for line in path.read_text(encoding='utf-8').splitlines():
            if not line.strip():
                continue
            event = json.loads(line)
            if event.get('event') != 'discovery_completed':
                continue
            urls = event.get('urls') or []
            if isinstance(urls, str):
                urls = ast.literal_eval(urls)
            page = re.sub(r'\?.*', '', event['url']).split('tim-viec-lam-', 1)[1]
            for url in urls:
                pages[_job_id(url)].add(page)
    return pages


def _page_category(page):
    match = re.search(r'-cr(\d+)(?:cb(\d+))?(?:cl\d+)?$', page)
    if not match:
        return None  # keyword search, no category
    top, sub = match.groups()
    return TOPCV_SUBCATEGORY.get((top, sub), TOPCV_CATEGORY.get(top))


def text_category(text, candidates=None):
    """First rule matching the job_category text, limited to candidates if given."""
    folded = _fold(text)
    if not folded:
        return None
    for label, rx in _TEXT_RULES:
        if (candidates is None or label in candidates) and rx.search(folded):
            return label
    return None


def company_industry_line(url):
    """The 'Ngành nghề:' line from the saved TopCV page, or None."""
    path = CRAWL_DIR / 'sources' / (hashlib.sha256(url.encode()).hexdigest()[:20] + '.markdown')
    if not path.exists():
        return None
    match = re.search(r'^\s*Ngành nghề\s*:\s*(.+?)\s*$', path.read_text(encoding='utf-8'), re.M)
    return match.group(1) if match else None


def _read_industry_map():
    with INDUSTRY_MAP_PATH.open(encoding='utf-8', newline='') as handle:
        rows = list(csv.DictReader(handle))
    return ({_fold(r['value']): r['vsic_code'] for r in rows if r['source'] == 'page'},
            {_fold(r['value']): r['vsic_code'] for r in rows if r['source'] == 'llm'})


def fallback_pages(pages):
    """Search pages that show a general job list rather than their own category's jobs."""
    by_page = defaultdict(set)
    for job, found in pages.items():
        for page in found:
            by_page[page].add(job)
    similar = defaultdict(int)
    names = sorted(by_page)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            smaller = min(len(by_page[a]), len(by_page[b]))
            if smaller and len(by_page[a] & by_page[b]) >= FALLBACK_OVERLAP * smaller:
                similar[a] += 1
                similar[b] += 1
    return {page for page, n in similar.items() if n >= FALLBACK_MIN_PAGES}


def load_jobs(software_publishing_is_tech=True):
    """The crawled CSV plus derived columns, one row per CSV row, in the same order.

    Added columns:
      url, company_name                       from the JSON source records
      job_category, job_category_source       derived job function (VietJobs labels)
      job_category_candidates                 categories of the pages the job was found on
                                              (general fallback pages are left out)
      job_category_text                       the crawler LLM's free-text job category
      industry, industry_source, vsic_code    derived company industry
      nganh_nghe                              the raw 'Ngành nghề' text used for `industry`
      data_search_only                        True if found only on the 9 data-focused searches
    """
    paths = [p for p in sorted(glob.glob(str(CRAWL_DIR / 'jobs' / '*.json')))
             if not Path(p).name.startswith('._')]
    records = [json.loads(Path(p).read_text(encoding='utf-8')) for p in paths]
    jobs = pd.read_csv(CSV_PATH)
    if len(jobs) != len(records) or any(
            _fold(a) != _fold(r['job_title']) for a, r in zip(jobs['job_title'], records)):
        raise ValueError('CSV rows do not line up with data/continuous/jobs/*.json; '
                         'run python3 crawling/export_csv.py first')

    pages = discovery_pages()
    ignored = fallback_pages(pages)
    page_map, llm_map = _read_industry_map()

    rows = []
    for record in records:
        found = pages.get(_job_id(record['url']), set())
        candidates = {_page_category(p) for p in found if p not in ignored} - {None}
        text = record.get('job_category')
        if len(candidates) == 1:
            category, source = next(iter(candidates)), 'topcv'
        elif candidates:
            category = text_category(text, candidates)
            source = 'topcv+text' if category else 'unresolved'
        else:
            category = text_category(text)
            source = 'text' if category else 'none'

        line = company_industry_line(record['url'])
        if line:
            code, ind_source, raw = page_map.get(_fold(line)), 'page', line
        elif record.get('industry'):
            code, ind_source, raw = llm_map.get(_fold(record['industry'])), 'llm', record['industry']
        else:
            code, ind_source, raw = None, 'none', None
        if raw and not code:
            ind_source = 'unmapped'

        rows.append({
            'url': record['url'], 'company_name': record.get('company_name'),
            'job_category': category, 'job_category_source': source,
            'job_category_candidates': sorted(candidates), 'job_category_text': text,
            'industry': industry_group(code, software_publishing_is_tech),
            'industry_source': ind_source, 'vsic_code': code or None, 'nganh_nghe': raw,
            'data_search_only': bool(found) and found <= DATA_SEARCH_PAGES,
        })
    derived = pd.DataFrame(rows, index=jobs.index)
    return jobs.drop(columns=['category']).join(derived)
