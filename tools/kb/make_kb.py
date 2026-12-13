"""Build the team knowledge-base documents KB1-KB5 as HTML.

Usage:  python tools/kb/make_kb.py [OUT_DIR]      (default: private/kb/html)
Print each HTML file to PDF with Edge, for example:
  msedge --headless=new --no-pdf-header-footer --print-to-pdf=KB5_Credit_Cards.pdf KB5_Credit_Cards.html
Every fact was copied from au.bank.in (KB1-KB4 on 11 Dec 2026, KB5 on 13 Dec 2026);
the page notes are in private/kb/source_notes.md. Then run tools/kb/build_facts.py.
"""
import os, sys, html
from pathlib import Path
OUT = sys.argv[1] if len(sys.argv) > 1 else str(Path(__file__).resolve().parents[2] / 'private' / 'kb' / 'html')
U = 'https://www.au.bank.in/'
READ = '11 December 2026'

CSS = """@page{size:A4;margin:15mm 16mm}
body{font:9.4pt/1.45 "Segoe UI",sans-serif;color:#1f1424;margin:0}
h1{font:300 22pt/1.15 "Segoe UI Semilight","Segoe UI";color:#2a1633;margin:0 0 3pt}
.sub{color:#5d5166;font-size:10.5pt;margin:0 0 8pt}
.note{border-left:3pt solid #d9455f;background:#fbf3f5;padding:6pt 9pt;margin:6pt 0 10pt;font-size:8.8pt}
h2{font-size:13pt;color:#2a1633;margin:14pt 0 2pt;break-after:avoid}
.src{font-size:7.8pt;color:#5d5166;margin:0 0 4pt;word-break:break-all}
table{width:100%;border-collapse:collapse;font-size:8.8pt;margin:2pt 0 6pt}
th{background:#2a1633;color:#fff;text-align:left;padding:4pt 5pt}
td{padding:4pt 5pt;border-bottom:.5pt solid #d8cfdc;vertical-align:top}
tr:nth-child(even) td{background:#f5f1f7}
tr{break-inside:avoid}
td.k{width:30%;font-weight:600}
.num td:not(:first-child),.num th:not(:first-child){text-align:right}
ul{margin:2pt 0 6pt;padding-left:14pt}li{margin-bottom:2pt}
.id{font:7.5pt Consolas,monospace;color:#8a7f90}"""

def doc(title, sub, sections):
    out = [f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{html.escape(title)}</title><style>{CSS}</style></head><body>',
           f'<h1>{html.escape(title)}</h1><p class="sub">{sub}</p>',
           '<div class="note"><b>Team-compiled knowledge base for the AUreka 2026 hackathon (UC3).</b> Not an official AU Small Finance Bank document. '
           f'Every fact was copied from AU Bank\'s public website on {READ}; the source page is listed under each section and each fact has an ID '
           'the voice agent cites. The agent must answer only from these facts and must not state any rate, fee or limit that is not here. '
           'Rates and charges change: re-check the source page before any real use. Where a page did not publish something, this document says so.</div>']
    for s in sections:
        out.append(f'<h2>{s["h"]}</h2>')
        out.append('<p class="src">Source: ' + ' · '.join(U + p for p in s['src']) + '</p>')
        if 'intro' in s: out.append(f'<p>{s["intro"]}</p>')
        if 'table' in s:
            cols, rows = s['table']
            cls = ' class="num"' if s.get('num') else ''
            out.append(f'<table{cls}><tr>' + ''.join(f'<th>{c}</th>' for c in cols) + '</tr>')
            out += ['<tr>' + ''.join(f'<td>{c}</td>' for c in r) + '</tr>' for r in rows]
            out.append('</table>')
        if 'facts' in s:
            out.append('<table>')
            for i, (k, v) in enumerate(s['facts'], 1):
                out.append(f'<tr><td class="k">{k}<br><span class="id">{s["id"]}-{i:02d}</span></td><td>{v}</td></tr>')
            out.append('</table>')
        if 'after' in s: out.append(f'<p>{s["after"]}</p>')
    out.append('</body></html>')
    return '\n'.join(out)

FD_T = ['7 days to 1 month 15 days','1 month 16 days to 3 months','3 months 1 day to 6 months','6 months 1 day to 12 months','12 months 1 day to 15 months',
        '15 months 1 day to 18 months','18 months 1 day to 24 months','24 months 1 day to 30 months','30 months 1 day to 36 months','36 months 1 day to 45 months',
        '45 months 1 day to less than 60 months','60 months to 120 months']
FD_G = ['3.50%','4.75%','5.25%','6.35%','7.10%','7.00%','7.00%','7.10%','7.40%','7.00%','6.75%','6.75%']
FD_GY = ['–','–','5.35%','6.50%','7.29%','7.19%','7.19%','7.29%','7.61%','7.19%','6.92%','6.92%']
FD_S = ['4.00%','5.25%','5.75%','6.85%','7.60%','7.50%','7.50%','7.60%','7.90%','7.50%','7.25%','7.25%']
FD_SY = ['–','–','5.88%','7.03%','7.82%','7.71%','7.71%','7.82%','8.14%','7.71%','7.45%','7.45%']
MP_G = ['–','–','5.23%','6.32%','7.06%','6.96%','6.96%','7.06%','7.35%','6.96%','6.71%','6.71%']
MP_S = ['–','–','5.72%','6.81%','7.55%','7.45%','7.45%','7.55%','7.85%','7.45%','7.21%','7.21%']
RD_T = ['3 months','4 to 6 months','7 to 12 months','13 to 15 months','16 to 18 months','19 to 24 months','25 to 30 months','31 to 36 months','37 to 45 months','46 to 59 months','60 to 120 months']
RD_G = ['4.75%','5.25%','6.35%','7.10%','7.00%','7.00%','7.10%','7.40%','7.00%','6.75%','6.75%']
RD_S = ['5.25%','5.75%','6.85%','7.60%','7.50%','7.50%','7.60%','7.90%','7.50%','7.25%','7.25%']
SA = [('Less than ₹1 lakh','2.50%'),('₹1 lakh to less than ₹3 lakh','2.50%'),('₹3 lakh to less than ₹5 lakh','2.75%'),('₹5 lakh to less than ₹10 lakh','3.50%'),
      ('₹10 lakh to less than ₹25 crore','6.50%'),('₹25 crore to less than ₹100 crore','6.75%'),('₹100 crore to less than ₹750 crore','7.00%*'),('₹750 crore and above','4.00%^')]

SA_SRC = 'interest-rates/savings-account-interest-rates'; FD_SRC = 'interest-rates/fixed-deposit-interest-rates'; RD_SRC = 'interest-rates/recurring-deposits-interest-rates'

rates_sections = [
 dict(h='Savings account interest rates (effective 1 October 2026)', src=[SA_SRC], num=True,
      intro='Applies to domestic, NRE and NRO savings accounts. Interest is calculated daily on the closing balance and paid monthly, at the end of each month.',
      table=(['Balance slab','Rate per annum'], SA),
      after='Below ₹100 crore, rates apply slab by slab to the part of the balance in each slab. *From ₹100 crore to less than ₹750 crore, 7.00% applies flat to the whole balance from ₹1 lakh (2.50% below ₹1 lakh). ^At ₹750 crore and above, 4.00% applies to the part at or above ₹750 crore. Formula: daily closing balance × rate × days ÷ 365. Worked example on the page: ₹1,00,000 at 2.50% for 30 days earns ₹205.'),
 dict(h='Fixed deposits below ₹3 crore: general and senior citizen', src=[FD_SRC], num=True,
      intro='General rates (domestic, NRE and NRO) are effective 1 September 2026. Senior citizen rates are effective 10 June 2026 and apply only to resident Indian individuals aged 60 and above who bank with AU, on resident deposits.',
      table=(['Tenure','General','Annualised yield','Senior citizen','Senior annualised yield'], [[t,a,b,c,d] for t,a,b,c,d in zip(FD_T,FD_G,FD_GY,FD_S,FD_SY)])),
 dict(h='Monthly payout fixed deposits below ₹3 crore (effective 1 September 2026)', src=[FD_SRC], num=True,
      intro='Monthly payout is available only for tenures above 3 months, at the discounted rates below.',
      table=(['Tenure','Resident / NRO','Senior citizen'], [[t,a,b] for t,a,b in zip(FD_T,MP_G,MP_S)])),
 dict(h='Non-callable fixed deposits, ₹1 crore 1 thousand to below ₹3 crore (effective 10 June 2026)', src=[FD_SRC], num=True,
      table=(['Tenure','Rate','Annualised'], [['12 months 1 day to 15 months','7.20%','7.40%'],['15 months 1 day to 18 months','7.10%','7.29%'],
             ['18 months 1 day to 24 months','7.10%','7.29%'],['24 months 1 day to 30 months','7.20%','7.40%'],['30 months 1 day to 36 months','7.50%','7.71%']])),
 dict(h='Recurring deposits (effective 1 September 2026)', src=[RD_SRC], num=True,
      intro='For resident individuals, NRO, NRE and corporate RDs. Senior citizen rates are for domestic individual senior citizens only. NRE RDs are for 12 months and above.',
      table=(['Tenure','Rate','Senior citizen'], [[t,a,b] for t,a,b in zip(RD_T,RD_G,RD_S)])),
 dict(h='Not published on the pages read', src=['personal-banking/home-loan/home-purchase-loan','personal-banking/personal-loan','personal-banking/gold-loan'],
      intro='Loan interest rates for home, personal, car and gold loans were not published on the product pages read. The agent must not quote a loan rate; it should offer the EMI calculator or a transfer to the loans team.'),
]

casa_sections = [
 dict(h='Savings accounts: overview', id='SA', src=['personal-banking/savings-account'], facts=[
  ('Headline rate','Up to 7% p.a. (on balances from ₹100 crore to less than ₹750 crore). Interest is credited monthly. Full slabs are in Rates at a Glance.'),
  ('General minimum balance','The FAQ states an average monthly balance (AMB) of ₹10,000 for urban branches and ₹5,000 for core branches. Each account type below has its own rule.'),
  ('Zero balance','Certain account types need no minimum balance (for example Digital and BSBDA). Open on the website or AU 0101 app, complete KYC with Aadhaar or PAN, and verify by OTP or video KYC.'),
  ('How to open','Keep PAN and Aadhaar ready, enter personal details, fund the account, and complete opening. Channels: AU 0101 app, AU 0101 NetBanking, Video Banking, a branch, or customer care on 1800 1200 1200.'),
  ('Video KYC','Must be 18 or older with KYC documents; needs a device with a camera and speaker, stable internet, good lighting, and a blank paper and pen for the signature. The Aadhaar number is verified by OTP on the registered mobile.'),
  ('KYC documents','Identity and address proof: Aadhaar, passport, voter ID, driving licence, NREGA job card signed by a state government official, or a National Population Register letter. Income or employment proof is mandatory for all customers.'),
  ('All savings accounts include','Monthly interest, video banking, AU debit card, easy access to funds, extended banking hours; dedicated relationship officer on select programs.')]),
 dict(h='AU BSBDA Savings Account', id='BSBDA', src=['personal-banking/savings-account/bsbda-savings-account'], facts=[
  ('What it is','Basic Savings Bank Deposit Account, designed under RBI guidance for economically weaker sections.'),
  ('Minimum balance','No average monthly balance requirement.'),
  ('Debit card','RuPay Classic Debit Card.'),
  ('Benefits','Free passbook, free email statements, unlimited cash deposits and withdrawals at AU branches, monthly interest.'),
  ('Eligibility','Citizen of India; must not hold another BSBDA at any bank, including AU; individual capacity only (not as Karta of an HUF).'),
  ('Rules','Only one BSBDA per bank. A BSBDA holder may also open another savings account in the same bank.'),
  ('How to apply','Visit a branch with KYC documents and passport-size photographs, or call 1800 1200 1200.')]),
 dict(h='AU Vikaas Savings Account', id='VIK', src=['personal-banking/savings-account/au-vikaas-savings-account'], facts=[
  ('Who it is for','The underbanked segment with annual income below ₹5 lakh; offered to select customers at AU\'s discretion; resident, 18+, with KYC.'),
  ('Minimum balance','AMB ₹1,000, waived with credits of ₹5,000 in a month or an active PMJJBY, PMSBY or APY scheme.'),
  ('Debit card and limits','AU RuPay Classic Debit Card; ATM withdrawal and purchase limit ₹20,000; up to 5 free ATM withdrawals at AU and other bank ATMs.'),
  ('Maximum credit','₹1,00,000 per month.'),
  ('How to apply','Any AU branch.')]),
 dict(h='AU Digital Savings Account', id='DIG', src=['personal-banking/savings-account/digital-savings-account'], facts=[
  ('Minimum balance','Zero balance; no minimum balance.'),
  ('Opening','Instant and paperless through Video Banking; Aadhaar and PAN required; keep the original PAN, blank paper and a blue or black pen.'),
  ('Debit card','AU RuPay Platinum Debit Card with personal accident cover ₹2,00,000, air accident cover ₹5,00,000 and purchase protection ₹20,000.'),
  ('Payments','Unlimited online payments by RTGS, NEFT, UPI and intra-bank transfer. Doorstep cash and cheque services.'),
  ('Eligibility','Citizen of India, 18 or older, with Government of India KYC documents.')]),
 dict(h='AU Value Savings Account', id='VAL', src=['personal-banking/savings-account/savings-account-value'], facts=[
  ('Minimum balance','Urban branches: AMB ₹10,000 or an FD of ₹1,00,000. Core branches: AMB ₹5,000 or an FD of ₹50,000.'),
  ('Debit card','AU Gold Debit Card with purchase protection, insurance cover and 100+ brand offers.'),
  ('Benefits','Video banking for service requests, 24x7 AU 0101 app and NetBanking, doorstep cash and cheque pick-up and delivery, paperless deposits.'),
  ('Eligibility','Citizen of India, 18 or older.'),
  ('Documents','Aadhaar, passport, driving licence, voter ID or NPR letter.'),
  ('Note','Savings Account Maximum, Premium and Exclusive were discontinued for new accounts from 16 May 2022.')]),
 dict(h='AU Platinum Savings Account', id='PLT', src=['personal-banking/savings-account/au-platinum'], facts=[
  ('Minimum balance','Collective AMB of ₹25,000 across the family members\' accounts.'),
  ('Family banking','Up to 3 additional family members (group of up to 4, blood relations: parents, children, spouse, siblings, grandparents, grandchildren).'),
  ('Benefits','AU Platinum Debit Card; lifetime 25% locker discount; zero markup and zero charges on international money transfers; special rates and lower processing fees on retail loans; AU Altura and AU LIT credit cards subject to credit approval; branded cheque book.'),
  ('Charges','No charge to join. If the balance is not maintained, charges apply as per the schedule of charges (au.bank.in/servicefee).')]),
 dict(h='AU Royale Savings Account', id='ROY', src=['premium-banking/savings-account/au-royale'], facts=[
  ('Minimum balance','Cumulative AMB above ₹1 lakh at group level, or an FD of ₹20 lakh at group level with tenure of 6 months or more.'),
  ('Non-maintenance charge','Nil for the opening month plus 3 months; then 6% of the AMB shortfall, maximum ₹600 per month.'),
  ('Family','Up to 5 family members share Royale privileges.'),
  ('Debit card benefits','2.5% markup on international merchant spends; 8 complimentary domestic airport lounge visits a year, only if ₹5,000 or more was spent on the Royale Debit Card in the previous calendar quarter (from 1 Oct 2024); fuel surcharge waiver. Card network Visa or MasterCard, chosen by the bank.'),
  ('Other benefits','Zero forex markup and zero charges on international money transfers; 50% locker discount (1 locker per family group, subject to availability and to group eligibility in any 3 of the previous 6 months, from 1 Aug 2025); dedicated relationship manager; service requests resolved within 1 working day; demat with zero annual maintenance; Zenith and Vetta credit cards (T&C apply).'),
  ('Documents','Application form, recent colour photograph, KYC (passport, voter ID or Aadhaar) and address proof (driving licence or utility bill).')]),
 dict(h='Debit card by account type', id='DC', src=['personal-banking/savings-account/bsbda-savings-account','personal-banking/savings-account/au-vikaas-savings-account','personal-banking/savings-account/digital-savings-account','personal-banking/savings-account/savings-account-value','personal-banking/savings-account/au-platinum','premium-banking/savings-account/au-royale'], facts=[
  ('BSBDA','RuPay Classic'),('Vikaas','RuPay Classic'),('Digital','RuPay Platinum'),('Value','AU Gold Debit Card'),('Platinum','AU Platinum Debit Card'),('Royale','AU Royale Debit Card (Visa or MasterCard)')]),
 dict(h='Fixed deposits', id='FD', src=['personal-banking/term-deposits/fixed-deposits', FD_SRC], facts=[
  ('Tenure','7 days to 10 years (120 months). Rates are in Rates at a Glance.'),
  ('Senior citizens','Up to 0.50% p.a. extra for resident Indian senior citizens (60+) on deposits below ₹3 crore, except non-callable deposits.'),
  ('Retail FD','A single FD below ₹3 crore.'),
  ('Rate applied','The rate on the date and time the bank receives the funds.'),
  ('Premature closure','Rate paid is the lower of the base rate for the contracted tenure or the base rate for the period the FD actually ran, with a 1% penalty (also for sweep-in and partial closures).'),
  ('Closed within 7 days','Domestic FD: no interest is paid.'),
  ('NRE FD','Tenures of 12 months and above only; no interest if closed before 1 year.'),
  ('Compounding and payout','On an anniversary basis. Monthly payout is available for tenures above 3 months, for individuals and non-individuals.'),
  ('Tax saver FD','AU 5 Year Tax Saving FD: tenure fixed at 60 months; tax savings up to ₹1,50,000.'),
  ('Sweep-in','FD sweep-in facility keeps liquidity with automatic fund management.')]),
 dict(h='Recurring deposits', id='RD', src=[RD_SRC], facts=[
  ('Tenure','3 to 120 months. Rates are in Rates at a Glance.'),
  ('Compounding','Quarterly, from the date each instalment is paid.'),
  ('Premature closure','Base rate for the period the RD ran, with a 1% penalty. Closed within a month: principal only, no interest, no penalty.'),
  ('Missed instalments','The bank may retry collection for 5 days. After 8 consecutive missed instalments the bank may close the RD (from 1 June 2026).'),
  ('Maturity','The RD matures at the end of the contracted tenure even if instalments are unpaid.')]),
]

assets_sections = [
 dict(h='Home loans', id='HL', src=['personal-banking/home-loan','personal-banking/home-loan/home-purchase-loan'], facts=[
  ('Types','Home Purchase, Home Construction (up to 100% of construction cost), Home Improvement (up to 100% of improvement cost), Balance Transfer with top-up, Home Top Up, Land Purchase and Construction.'),
  ('Eligibility (home purchase)','Indian resident; minimum age 21; at loan maturity at most 65 or retirement age for salaried (whichever is earlier) and 75 for self-employed.'),
  ('Tenure and amount','1 to 20 years; minimum loan ₹2,00,000.'),
  ('Income proof','Available for formal and informal income customers.'),
  ('Tax','Benefits under sections 24, 80EE and 80C of the Income Tax Act.'),
  ('Documents','ID, age and address proof (passport, voter ID, Aadhaar, PAN, driving licence). Salaried: salary slips, bank statements or Form 16. Self-employed: ITR and/or financials for 3 years. Signed application with photo, proof of business, last 6 months\' bank statements, allotment letter or sale agreement and builder payment receipts.'),
  ('Repayment','EMIs by standing instruction, NACH or electronic transfer. Keep enough balance 2 to 3 days before the EMI due date.'),
  ('Interest rate','Not published on the page. Do not quote one.'),
  ('How to apply','On the AU website or at a branch.')]),
 dict(h='Personal loan', id='PL', src=['personal-banking/personal-loan'], facts=[
  ('Type','Unsecured; no collateral.'),
  ('Tenure','12 to 60 months.'),
  ('Amount','Eligibility section: up to ₹15,00,000. The same page\'s FAQ says ₹10,00,000. The page is inconsistent, so the agent should say "up to ₹15 lakh as per the eligibility terms" and transfer if the customer needs certainty.'),
  ('Age','At least 21 when applying; at most 65 at loan maturity. Indian resident.'),
  ('Processing fee','Up to 4% of the approved amount, minimum ₹2,000 (minimum relaxed for AU Royale and IVY customers), plus taxes.'),
  ('Other charges','No administration or documentation charges; stamp duty as per state law; overdue interest 3% per month on the outstanding amount.'),
  ('Foreclosure','Within 12 months of the last disbursement: 5% of the outstanding balance. After 12 months: 3%.'),
  ('Interest rate','Not published on the page. Do not quote one.'),
  ('How to apply','AU 0101 app or website (details, OTP, document upload), or at a branch. Existing customers may have pre-approved offers.')]),
 dict(h='Gold loan', id='GL', src=['personal-banking/gold-loan'], facts=[
  ('Amount','₹20,000 to ₹1,00,00,000.'),
  ('Loan to value','Up to 84% (agriculture and consumption loans).'),
  ('Tenure','6 to 36 months (FAQ).'),
  ('Income proof','Not required up to ₹10 lakh, subject to satisfactory credit history.'),
  ('Eligibility','Resident of India, aged 18 to 75, owns the jewellery, purity 18 to 22 carat.'),
  ('Charges','Processing up to ₹1,000; valuation up to ₹300; stamp duty as per state law; foreclosure within 90 days 1.5% of balance (not for floating-rate loans); GST extra.'),
  ('Valuation','Gold rate is the lower of the previous day\'s 22K closing price or the 30-day average 22K closing price (IBJA), reduced by the 30-day standard deviation. Stones and other non-gold parts are deducted. Eligible amount = net weight × gold rate × LTV.'),
  ('Documents','ID and address proof (Aadhaar, passport, driving licence, voter ID), PAN.'),
  ('Interest rate','Not published on the page. Do not quote one.'),
  ('How to apply','Branch, online form, 1800 1200 1200, customercare@aubank.in, or the relationship manager.')]),
 dict(h='Car loans', id='CL', src=['personal-banking/vehicle-loan/car-loan'], facts=[
  ('Types','Personal Car Loan and Commercial Car Loan; 2,500+ touchpoints in 500+ cities.'),
  ('Details','Rates, eligibility and charges were not on the hub page read. The agent should transfer to the loans team.')]),
 dict(h='Existing loan servicing (for the voice agent)', id='LS', src=['personal-banking/home-loan'], facts=[
  ('EMI due date','EMIs are presented on the due date in the repayment schedule or sanction letter. Customers should keep enough balance 2 to 3 days before.'),
  ('Customer-specific figures','Loan balance, EMI amount, EMIs paid and left, and due date come only from the customer\'s record in core banking, never from this document.')]),
]

mf_sections = [
 dict(h='Mutual funds', id='MF', src=['personal-banking/mutual-funds'], facts=[
  ('AU\'s role','AMFI-registered mutual fund and SIF distributor, ARN-124591 (first registered 23 June 2017, valid to 30 June 2029). AU distributes; it does not manage the funds.'),
  ('Eligibility','Must be KYC compliant. KYC status can be checked with CVL, NSE KRA, NDML, CAMS or Karvy KRA.'),
  ('Minimum investment','As low as ₹100 for most funds.'),
  ('Liquidity and options','Units can be sold on any business day at current value. Most funds offer auto-invest, withdrawal and dividend reinvestment. Funds can be chosen by market cap, theme or sector.'),
  ('Fund houses (41)','360 One, Abakkus, Aditya Birla Sun Life, Axis, Bajaj Finserv, Bandhan, Bank of India, Baroda BNP Paribas, Canara Robeco, DSP, Edelweiss, Franklin Templeton, HDFC, Helios, HSBC, ICICI Prudential, Invesco, ITI, JM Financial, Kotak, LIC, Mahindra Manulife, Mirae Asset, Motilal Oswal, NAVI, Nippon India, Old Bridge, PGIM India, PPFAS, Quant, Quantum, Samco, SBI, Shriram, Sundaram, Tata, The Wealth Company, Trust, Union, UTI, WhiteOak Capital.'),
  ('Voluntary','Buying any investment is voluntary and is not linked to, or a condition of, any banking product.'),
  ('Referral only','PMS, AIFs, GIFT City funds and bonds are offered on a referral basis only.'),
  ('Mandatory disclaimer','Mutual fund investments are subject to market risks; read all scheme-related documents carefully. The agent must say this whenever it discusses mutual funds and must not recommend a specific scheme or predict returns.'),
  ('Help','1800 1200 1200 or customercare@aubank.in.')]),
 dict(h='3-in-1 account (savings + demat + trading)', id='3IN1', src=['personal-banking/3-in-1-account'], facts=[
  ('What it is','An AU savings account linked to a demat and trading account.'),
  ('Interest','Only the trade amount is put on temporary hold; the money stays in the savings account and earns interest until the trade is executed.'),
  ('Charges','Demat and trading account opened free of cost, with no hidden charges.'),
  ('Features','Dedicated advisor, intelligent advisory portfolio, HNI advisory desk, Research 360 app; equity, commodity, currency and E-Gold; call-and-trade during market hours.'),
  ('How to open','AU 0101 app → Wealth & Insurance → Equity Trading. Keep PAN, address proof and a photo ready. The account is created instantly.'),
  ('Not published','The partner broker was not named on the page read.')]),
 dict(h='Insurance: how AU sells it', id='INS', src=['personal-banking/insurance-service/our-insurance-partners','personal-banking/health-insurance','personal-banking/life-insurance'], facts=[
  ('Licence','AU acts under a Corporate Agency licence with an open architecture, partnering with several life, health and general insurers.'),
  ('How to buy','Compare and buy in the AU 0101 app, or through the relationship manager.'),
  ('Fraud warning','IRDAI and its officials do not sell insurance or announce bonuses. Anyone getting such calls should file a police complaint with the details.'),
  ('Agent rule','The agent explains product types and partners only. Premiums, cover amounts and claims depend on the insurer and the policy, so it must transfer for quotes or claims.')]),
 dict(h='Health insurance', id='HI', src=['personal-banking/health-insurance','personal-banking/insurance-service/our-insurance-partners'], facts=[
  ('Plan types','Hospitalization, Critical Illness, Personal Accident, Top Up / Super Top Up.'),
  ('Partners','Aditya Birla Health Insurance (since 3 Oct 2017), Care Health Insurance (2 Nov 2020), Star Health and Allied Insurance (6 Sep 2023).'),
  ('Things to check (from the page)','Cover amount, pre- and post-hospitalisation cover, waiting periods for pre-existing diseases, network hospitals for cashless treatment, sub-limits, room rent caps and co-payment, family floater vs individual, no-claim bonus.')]),
 dict(h='Life insurance', id='LI', src=['personal-banking/life-insurance','personal-banking/insurance-service/our-insurance-partners'], facts=[
  ('Plan types','Savings Plan, Investment Plan, Health Plan, Term Plan.'),
  ('Partners','Generali Central Life (since 2 Apr 2018), ICICI Life (28 Dec 2020), HDFC Life (16 Dec 2022), Bajaj Life (6 Sep 2023), Kotak Mahindra Life (9 Sep 2024), Bharti AXA Life (28 Nov 2024), LIC (30 Jun 2025), SBI Life (25 Jul 2025).'),
  ('General insurance partners','Cholamandalam MS (27 Oct 2017), TATA AIG (30 Sep 2019), ICICI Lombard (8 Nov 2022), United India (6 Sep 2024).')]),
]


CC_READ = '13 December 2026'
CC = 'personal-banking/credit-cards/'
cards_sections = [
 dict(h='Credit cards: rules for every card below', id='CC', src=['personal-banking/credit-cards', 'credit-cards/mitc(with-schedule-of-charges).pdf'], facts=[
  ('Eligibility','Resident Indian. Primary cardholder: salaried 21 to 60 years, self-employed 25 to 65 years. Add-on cardholder: over 18. The page says these criteria are indicative and the bank may approve or decline any application.'),
  ('Fees in this KB','Only the joining or annual membership fee and its waiver, as shown on each card page. Interest, late payment and other charges are in the MITC and Key Fact Statement and are not in this KB, so the agent must not quote them.'),
  ('Read on','Card pages read on ' + CC_READ + '. Card benefits and fees change often; re-check the page before real use.')]),
 dict(h='AU Vetta Credit Card', id='VET', src=[CC + 'vetta-credit-card'], facts=[
  ('Rewards','4 Reward Points per ₹100 on grocery and departmental stores; 2 per ₹100 on other retail spends; 1 per ₹100 on insurance, utility and telecom.'),
  ('Milestones','500 bonus Reward Points on ₹50,000 retail spends in a quarter and another 1,000 on reaching ₹1 lakh in the quarter (fuel and cash withdrawal excluded); ₹1,000 worth of vouchers on ₹2.5 lakh retail spends in a year; 1,000 bonus Reward Points for a retail transaction on your birthday.'),
  ('Lounge access','1 complimentary domestic airport lounge visit per calendar quarter; from 10 April 2026 this needs a minimum spend of ₹50,000 in a calendar quarter. 4 complimentary international airport lounge visits a year (1 per quarter) with Priority Pass; Priority Pass use within India is chargeable. 2 complimentary railway lounge visits per calendar quarter.'),
  ('Other benefits','Air accident cover up to ₹50 lakh; 3.49% cross-currency markup; 1% fuel surcharge waiver (up to ₹100) on transactions of ₹400 to ₹5,000; global concierge; free add-on cards; zero liability on fraud after the card loss is reported.'),
  ('Annual fee','₹2,999 plus taxes. First year waived on ₹40,000 retail spends within 90 days of card set-up; from the second year waived on ₹1,50,000 retail spends in the previous card anniversary year.')]),
 dict(h='AU Altura Credit Card', id='ALT', src=[CC + 'altura-credit-card'], facts=[
  ('Cashback','2% on groceries, departmental stores and utility bill payments; 1% on other retail spends; an extra ₹50 cashback on retail spends of at least ₹10,000 in a statement cycle.'),
  ('Lounge access','8 complimentary railway lounge visits a year. No airport lounge access is listed on the page.'),
  ('Other benefits','1% fuel surcharge waiver (up to ₹100) on transactions of ₹400 to ₹5,000; free device protection plan; EMI on transactions of ₹2,000 or more with zero processing fee; free add-on cards.'),
  ('Annual fee','₹199 plus GST. First year waived on ₹10,000 retail spends within 90 days of card set-up; from the second year waived on ₹40,000 retail spends in the previous card anniversary year.')]),
 dict(h='AU Altura Plus Credit Card', id='ALTP', src=[CC + 'altura-plus-credit-card'], facts=[
  ('Cashback and rewards','1.5% cashback on offline (card machine) spends, plus 1 Reward Point per ₹100 on offline spends; 2X Reward Points on online spends.'),
  ('Milestone','500 bonus Reward Points on retail spends of ₹20,000 or more in a calendar month.'),
  ('Lounge access','8 complimentary IRCTC railway lounge visits for you and your family. No airport lounge access is listed on the page.'),
  ('Other benefits','1% fuel surcharge waiver (up to ₹100) on transactions of ₹400 to ₹5,000; free device protection plan; lifetime free add-on cards.'),
  ('Annual fee','₹499 plus GST. First year waived on ₹20,000 retail spends within 90 days of card set-up; from the second year waived on ₹80,000 retail spends in the previous card anniversary year.')]),
 dict(h='AU Zenith Credit Card', id='ZEN', src=[CC + 'zenith-credit-card'], facts=[
  ('Rewards','Up to 5x Reward Points (accelerated on dining, groceries and more); 1,000 bonus Reward Points on retail spends of ₹50,000 or more in a statement cycle; 2,500 bonus Reward Points for a retail transaction on your birthday.'),
  ('Lounge access','8 complimentary domestic airport lounge visits a year (2 per quarter), only after retail spends of ₹50,000 or more in the preceding calendar quarter. 8 complimentary international airport lounge visits a year (2 per quarter) with Priority Pass, issued on request; Priority Pass use within India is chargeable.'),
  ('Other benefits','3.49% cross-currency markup; 24x7 global concierge on 1800 210 0298; 1% fuel surcharge waiver (up to ₹100) on transactions of ₹400 to ₹5,000; air accident cover and purchase protection (amounts not stated on the page).'),
  ('Annual fee','₹7,999 plus taxes. First year waived on ₹1,25,000 retail spends within 90 days of card set-up; from the second year waived on ₹5,00,000 retail spends in the previous card anniversary year.')]),
 dict(h='AU Zenith+ Credit Card', id='ZENP', src=['premium-banking/credit-cards/zenith-plus-credit-card'], facts=[
  ('Card and welcome','Metal card. Welcome benefit: a brand voucher worth ₹5,000 or 5,000 Reward Points; complimentary Taj Epicure Preferred membership.'),
  ('Rewards','Up to 2 Reward Points per ₹100 on dining, travel and international spends; monthly milestone benefits (amounts not stated in the part of the page read).'),
  ('Lounge access','16 complimentary domestic airport lounge visits a year (4 per quarter); 16 complimentary international airport lounge visits a year (4 per quarter) with Priority Pass; 4 complimentary airport meet-and-assist services a year (1 per quarter).'),
  ('Other benefits','Zero foreign markup on international transactions; 1% fuel surcharge waiver (up to ₹1,000 per statement cycle) on transactions of ₹400 to ₹5,000; up to 16 buy-one-get-one BookMyShow tickets a year (4 per quarter, up to ₹500 off per ticket); golf games or lessons; 24x7 concierge.'),
  ('Annual fee','Joining and annual fee ₹4,999 plus taxes; from the second year waived on ₹8 lakh net retail spends in the previous card anniversary year.'),
  ('Eligibility','Monthly net income of ₹2.5 lakh, plus the common rules in CC-01.')]),
 dict(h='AU LIT Credit Card', id='LIT', src=[CC + 'lit-credit-card'], facts=[
  ('How it works','Customisable card: choose features, pay only for the ones you use, and switch them on or off; features start at ₹49 per quarter.'),
  ('Annual fee','Lifetime free: no joining or annual fee.'),
  ('Lounge access','Airport lounge access is a paid feature at ₹399, with a maximum of 2 visits for a 90-day period.'),
  ('Feature examples','1% fuel surcharge waiver on ₹400 to ₹5,000 transactions for ₹49; extra 5% cashback on spends of at least ₹10,000 or 2% on at least ₹15,000 (milestone feature at ₹199); ZEE5 for ₹99 plus GST; Amazon Prime for ₹299 plus GST; a ₹200 Amazon Pay voucher for ₹50; up to 10x Reward Points.'),
  ('Protection','Card liability cover up to ₹1.5 lakh; credit shield up to ₹1.5 lakh.')]),
]

docs = [('KB1_CASA_TD.html','CASA + TD Knowledge Base','Savings accounts and term deposits · AU Small Finance Bank (public information)',casa_sections),
        ('KB2_Assets.html','Assets Knowledge Base','Loans · AU Small Finance Bank (public information)',assets_sections),
        ('KB3_MF_HI_LI_3in1.html','MF, HI, LI and 3-in-1 Knowledge Base','Mutual funds, health and life insurance, 3-in-1 account · AU Small Finance Bank (public information)',mf_sections),
        ('KB5_Credit_Cards.html','Credit Cards Knowledge Base','Vetta, Altura, Altura Plus, Zenith, Zenith+ and LIT · AU Small Finance Bank (public information)',cards_sections),
        ('KB4_Rates_at_a_Glance.html','Rates at a Glance','Savings, FD and RD interest rates as published on ' + READ + ' · AU Small Finance Bank (public information)',rates_sections)]
os.makedirs(OUT, exist_ok=True)
for f, t, s, sec in docs:
    page = doc(t, s, sec)
    if f.startswith('KB5'): page = page.replace(READ, CC_READ)
    open(os.path.join(OUT, f), 'w', encoding='utf-8').write(page)
print('ok')
