import json, urllib.request, sys, os
B="https://api.usaspending.gov/api/v2/"
OUT="/tmp/usa/raw"; os.makedirs(OUT,exist_ok=True)
def post(path, body):
    r=urllib.request.Request(B+path, data=json.dumps(body).encode(), headers={"Content-Type":"application/json"})
    return json.load(urllib.request.urlopen(r, timeout=120))
TP=[{"start_date":"2007-10-01","end_date":"2026-12-31"}]
def filt(rec, codes=None):
    f={"recipient_search_text":[rec],"time_period":TP}
    if codes: f["award_type_codes"]=codes
    return f
CONTRACT=["A","B","C","D"]; IDV=["IDV_A","IDV_B","IDV_B_A","IDV_B_B","IDV_B_C","IDV_C","IDV_D","IDV_E"]
GRANTS=["02","03","04","05"]
fields=["Award ID","Recipient Name","Recipient UEI","Award Amount","Total Outlays","Description","Start Date","End Date","Awarding Agency","Awarding Sub Agency","Funding Agency","Contract Award Type","generated_internal_id","Last Modified Date","def_codes"]
def awards(rec, codes, name, sub=False):
    res=[]; page=1
    flds = fields if not sub else ["Sub-Award ID","Sub-Award Type","Sub-Awardee Name","Sub-Recipient UEI","Sub-Award Date","Sub-Award Amount","Awarding Agency","Awarding Sub Agency","Prime Award ID","Prime Recipient Name","Prime Award Recipient UEI","Sub-Award Description","prime_award_generated_internal_id"]
    while True:
        b={"filters":filt(rec,codes),"fields":flds,"limit":100,"page":page,"subawards":sub,"sort":flds[5] if sub else "Award Amount","order":"desc"}
        if sub: b["spending_level"]="subawards"
        d=post("search/spending_by_award/",b)
        if "results" not in d: print(name,d); break
        res+=d["results"]
        if not d.get("page_metadata",{}).get("hasNext"): break
        page+=1
    json.dump(res,open(f"{OUT}/{name}.json","w"),indent=1); print(name,len(res))
for rec,tag in [("E9T7F9N2ERR4","nava"),("WFCXH3WKD4K7","aquianava")]:
    awards(rec,CONTRACT,f"{tag}_contracts"); awards(rec,IDV,f"{tag}_idvs"); awards(rec,GRANTS,f"{tag}_grants")
    awards(rec,CONTRACT,f"{tag}_subs_under_prime",sub=True)
