"""Check extra printed amounts/rates even if the expected answer also appears."""
import os,sys,json,re
from pathlib import Path
from decimal import Decimal
import openpyxl

wb=openpyxl.load_workbook(os.environ["SWARSETU_STANDIN_XLSX"],read_only=True,data_only=True)
src=iter(wb["Customer_Master"].values)
header=next(src)
rows=[dict(zip(header,row)) for row in src]
wb.close()
fields={"fd":["FD_Balance"],"loan":["EMI_Amount"],"credit":["CC_Outstanding","CC_Limit"]}
def num(x):
    return Decimal(str(x).replace(",",""))
for path in sys.argv[1:]:
    count=0
    bad=[]
    for i,item in enumerate(json.loads(Path(path).read_text(encoding="utf8"))["results"]):
        row=rows[item["row"]]
        kind=item["kind"]
        valid=[row[f] for f in fields.get(kind,[])]
        if kind in ("balance","transactions"):
            valid=item["expected"]
        for money,rate in re.findall(r"₹\s*(-?[\d,]+(?:\.\d+)?)|(\d+(?:\.\d+)?)\s*%",item["answer"]):
            count+=1
            allowed=valid if money else ([row["FD_Interest_Rate_Pct"]] if kind=="fd" else [])
            if not any(num(money or rate)==num(v) for v in allowed if v is not None):
                bad.append(i+1)
    print(Path(path).name,count,"figures,",len(bad),"outside expected values; sample turn indices",bad[:10])
