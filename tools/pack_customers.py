"""Pack only approved synthetic stand-in rows for private server-side configuration."""
import base64, json, lzma, sys
from pathlib import Path
from openpyxl import load_workbook

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from judge_demo import workbook


def pack(path):
    data=workbook(path,json.loads((ROOT/"judge/standin_mapping.json").read_text()))
    data["kind"]="standin"
    book=load_workbook(path,read_only=True,data_only=True)
    rows=book["Customer_Master"].values
    headers=next(rows)
    people={str(r["CIF_ID"]):[str(r["Mobile_Number"]),str(r["Customer_Name"])]
            for values in rows if (r:=dict(zip(headers,values))).get("CIF_ID")}
    book.close()
    if len(people)!=100 or len(data["transactions"])!=1742:
        raise ValueError("Unexpected stand-in workbook size")
    for c in data["customers"]:
        c["mobile"],c["name"]=people[c["id"]]
    for t in data["transactions"]:
        del t["id"]
    return base64.b64encode(lzma.compress(json.dumps(data,ensure_ascii=False,separators=(",",":")).encode())).decode()


if __name__=="__main__":
    output=Path(sys.argv[2]).resolve()
    if ROOT in output.parents:
        raise ValueError("Save outside the repository")
    payload=pack(Path(sys.argv[1]))
    output.write_text(payload)
    print("Packed characters",len(payload))
