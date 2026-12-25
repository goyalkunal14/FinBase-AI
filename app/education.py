"""Separate banking-learning library. No article represents a FinBase policy.

The local guide provides original educational notes and official further-reading
links; it is never added to the assignment-policy index or benchmark.
"""
from dataclasses import dataclass
from pathlib import Path
import json, re
from difflib import SequenceMatcher

DATA = json.loads((Path(__file__).resolve().parents[1]/'data'/'banking_education.json').read_text(encoding='utf-8'))

@dataclass(frozen=True)
class Article:
    id: str
    title: str
    category: str
    aliases: list[str]
    text: str
    reference_title: str
    url: str
    @property
    def section(self): return self.category
    def public(self,score=1.0):
        return {'id':self.id,'doc_id':'banking-education','filename':'banking_education.json','title':self.title,'section':self.category,'page':None,'end_page':None,'text':self.text,'kind':'education','url':self.url,'reference_title':self.reference_title,'aliases':self.aliases,'score':round(float(score),3)}

ARTICLES=[Article(**a) for a in DATA['articles']]
BY_ID={a.id:a for a in ARTICLES}
LOAN_PRODUCTS=DATA['loan_products']
LOAN_IDS={p['topic_id'] for p in LOAN_PRODUCTS}

def normalize(s):
    s=s.lower().replace('’',"'")
    s=re.sub(r"\b(?:waht|whta|wat)\b",'what',s)
    s=re.sub(r'\b(?:lone|laon|loen|lon|loanss)\b','loan',s)
    s=re.sub(r'\b(?:lones|laons|loens)\b','loans',s)
    s=re.sub(r'\b(?:intrest|intrset|intrestt|interst)\b','interest',s)
    s=re.sub(r'\b(?:precentage|persentage|precent|persent|percantage)\b','percentage',s)
    s=re.sub(r'\b(?:aply|aplly)\b','apply',s)
    s=re.sub(r'\b(?:vehical|vehicel)\b','vehicle',s)
    s=re.sub(r"\bwhat(?:'s|s)\b",'what is',s)
    return ' '.join(re.findall(r'[a-z0-9]+',s))

PREFIX=r'^(?:(?:what (?:is|are)|define|meaning of|explain|tell me about|what do you mean by|give me information about)\s+)(?:(?:a|an|the)\s+)?'
def subject(q):
    q=normalize(q)
    q=re.sub(PREFIX,'',q)
    q=re.sub(r'\s+(?:in banking|in simple words|in simple terms|in detail|please|full form|meaning)$','',q)
    return q.strip()

# Refuse sensitive account lookups and requests to compromise access; the
# learning guide has no real banking connection or personal customer records.
def account_lookup(q):
    q=normalize(q)
    return bool(re.search(r'\b(?:what (?:is|are)|show(?: me)?|give(?: me)?|check|retrieve|tell me|display|find|fetch)\s+my\s+(?:(?:bank|savings|current|credit card|debit card)\s+)?(?:account\s+number|account\s+balance|balance|card\s+number|pin|otp|password|transaction\s+id|credit\s+limit|statement|credit score)\b',q) and not q.startswith(('how to ','how do i ','how can i ','how should i ')))

def restricted(q):
    q=normalize(q)
    return bool(re.search(r'\b(?:hack|steal|bypass|crack|brute force|forge|phish|launder|rob)\b',q) and not re.search(r'\b(?:avoid|prevent|protect|report|recognize|recognise|victim)\b',q))

def exact_intent(q):
    term=subject(q)
    return [a for a in ARTICLES if term in {normalize(x) for x in a.aliases}]

def general_intent(question):
    q=normalize(question)
    return bool(exact_intent(q) or re.match(PREFIX,q) or re.search(r'\b(?:difference between|compare|versus|vs|full form|meaning of|how (?:does|do) .+ work|what (?:is|are) .+ used for)\b',q))

def external_bank(q):
    return bool(re.search(r'\b(?:sbi|hdfc|icici|axis bank|kotak|pnb|punjab national bank|bank of baroda|canara bank|union bank|yes bank|idfc|indusind|hsbc|standard chartered|citibank|dbs bank|state bank of india)\b',normalize(q)))

def lookup(question,k=4):
    q=normalize(question); term=subject(q)
    if not q or account_lookup(q) or restricted(q): return []
    exact=exact_intent(q)
    if exact: return [(a,1.0) for a in exact[:k]]
    # Match complete words/phrases. Favor specific procedural aliases over broad
    # concepts and never use a weak match merely because every query has a top hit.
    found=[]; qwords=set(q.split())
    for a in ARTICLES:
        score=0.; matched=''
        for alias in a.aliases:
            name=normalize(alias); words=name.split()
            if not re.search(r'(?<!\w)'+re.escape(name)+r'(?!\w)',q): continue
            # One-word generic matches require an explicitly banking-oriented query.
            if name in {'bank','banks','banking','risk','saving','savings','loan','loans','stock','stocks','interest','shares','bond','bonds','credit','inflation'}:
                if not (general_intent_simple(q) or len(qwords)<=3): continue
                if re.search(r'\b(?:river|blood|data|food|memory|robbery|power|aircraft)\b',q): continue
            value=min(.96,.52+.12*len(words)+.007*len(name))
            if value>score: score,matched=value,name
        if score: found.append((a,score,matched))
    if found:
        found.sort(key=lambda h:(-h[1],h[0].id))
        # Keep separately-mentioned topics for comparisons; suppress generic
        # topics already covered by longer matched phrases (card vs card bill).
        kept=[]
        for a,score,name in found:
            if any(name!=old and re.search(r'(?<!\w)'+re.escape(name)+r'(?!\w)',old) for _,_,old in kept): continue
            kept.append((a,score,name))
        return [(a,s) for a,s,_ in kept[:k]]
    # Tolerate minor misspellings of specific multiword terms (e.g. net banikng)
    # only for short definition-style requests; avoid fuzzy matching acronyms.
    if len(term.split())<=4 and len(term)>=7 and not re.search(r'\b(?:river|blood|food|data|robbery)\b',term):
        best=[]
        for a in ARTICLES:
            match=max((SequenceMatcher(None,term,normalize(x)).ratio() for x in a.aliases if len(normalize(x))>=7),default=0)
            if match>=.86: best.append((a,match))
        best.sort(key=lambda x:-x[1])
        if best and (len(best)==1 or best[0][1]-best[1][1]>=.03): return best[:1]
    return []

def general_intent_simple(q):
    return bool(re.search(r'\b(?:what|explain|define|meaning|difference|types|benefits|how|why|services|banking|account|deposit|finance|money|repayment|investment|credit|payment)\b',q))

def catalog():
    return {'count':len(ARTICLES),'articles':[{'id':a.id,'title':a.title,'category':a.category,'reference_title':a.reference_title,'aliases':a.aliases} for a in ARTICLES]}


def loan_route(question):
    """Structured local routing for supported loan conversations.

    Return real learning articles, never guessed rates. The policy index and
    its benchmark remain independent of this customer-education route.
    """
    q=normalize(question)
    exact=exact_intent(question)
    if exact and exact[0].id.startswith('rate-'):
        return [(exact[0],1.)]
    if re.search(r'\b(?:hack|steal|river|blood|memory|computer|software)\b',q):
        return []
    # Do not override targeted policy/repayment questions in Auto mode.
    if re.search(r'\b(?:foreclosure|foreclose|prepayment|prepay|bounce|penalty|refund|late payment|overdue|close|closure|noc)\b',q):
        return []
    product_hits=[]
    first=q.split(' previous topic ')[0]
    for target in (first,q):
        matches=[]
        for product in LOAN_PRODUCTS:
            article=BY_ID[product['topic_id']]
            if any(re.search(r'(?<!\w)'+re.escape(normalize(alias))+r'(?!\w)',target) for alias in article.aliases):
                matches.append(product)
        if matches:
            product_hits=matches
            break
    # "loan for studying abroad", "loan for house" and similar wording.
    if not product_hits and re.search(r'\bloans?\b',q):
        hints={'education-loan':r'\b(?:study|studies|student|college|university|abroad|tuition|education|masters)\b',
               'home-loan':r'\b(?:house|home|housing|flat|apartment)\b',
               'vehicle-loan':r'\b(?:car|bike|vehicle|two wheeler|motorcycle)\b',
               'business-loan':r'\b(?:business|msme|startup|shop|working capital)\b',
               'gold-loan':r'\bgold\b','fd-loan':r'\b(?:fd|fixed deposit)\b',
               'agri-loan':r'\b(?:farm|crop|agriculture|farmer)\b'}
        product_hits=[p for p in LOAN_PRODUCTS if p['topic_id'] in hints and re.search(hints[p['topic_id']],first)]
    rate=bool(re.search(r'\b(?:rate|rates|interest|percentage|percent|roi|apr)\b',q))
    procedure=bool(re.search(r'\b(?:how|apply|take|get|obtain|avail|application|process|procedure|documents?|requirements?|eligib\w*|types?|details?|information|compare|difference|collateral|without|security|borrow|borrowing)\b',q))
    broad=bool(re.search(r'\b(?:loans?|borrowing|borrow money)\b',q))
    # A configured bank name other than SBI must never inherit SBI rates.
    # Strip SBI before detecting other named lenders.
    others=external_bank(re.sub(r'\b(?:sbi|state bank of india)\b','',q))
    if product_hits and (procedure or rate or exact or broad):
        result=[]
        for product in product_hits:
            result.append((BY_ID[product['topic_id']],1.))
            if product['rate_id'] and not others:
                result.append((BY_ID[product['rate_id']],1.))
        return result
    if broad and (procedure or rate or (exact and exact[0].id=='loan')):
        if exact and exact[0].id not in {'loan','loan-rate-basics'}:
            return []
        result=[(BY_ID['loan' if not rate else 'loan-rate-basics'],1.)]
        if not others and (rate or re.search(r'\b(?:take|get|apply|types|compare|details)\b',q)):
            result += [(BY_ID[p['rate_id']],1.) for p in LOAN_PRODUCTS if p['rate_id']]
        if rate:
            result.append((BY_ID['business-loan'],1.))
        return result
    return []

def loan_catalog():
    return {'products':LOAN_PRODUCTS,'checked':'2026-12-25',
            'note':'Official SBI examples with source dates; not live rates or FinBase offers. Other rates require a product-specific quote.'}

def deposit_rate_route(question):
    q=normalize(question)
    exact=exact_intent(question)
    if exact and exact[0].id.startswith('rate-'):return [(exact[0],1.)]
    if re.search(r'\bloans?\b',q): return []
    if not re.search(r'\b(?:rate|rates|interest|percentage|percent|roi)\b',q):return []
    if re.search(r'\b(?:fees|charges|penalty|premature|withdrawal)\b',q):return []
    others=external_bank(re.sub(r'\b(?:sbi|state bank of india)\b','',q))
    topics=[]
    if re.search(r'\b(?:fixed deposits?|fd|term deposits?)\b',q):topics.append('fd')
    if re.search(r'\b(?:savings? (?:bank )?accounts?|savings? deposit)\b',q):topics.append('savings-account')
    if re.search(r'\b(?:rd|recurring deposits?)\b',q):topics.append('rd')
    result=[]
    for topic in topics:
        result.append((BY_ID[topic],1.))
        key={'fd':'rate-fd','savings-account':'rate-savings'}.get(topic)
        if key and not others:result.append((BY_ID[key],1.))
    return result
