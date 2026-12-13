import json, urllib.request, os
B="https://api.usaspending.gov/api/v2/"; OUT="/tmp/usa/raw"
def get(p): return json.load(urllib.request.urlopen(B+p, timeout=120))
def post(p,b):
    r=urllib.request.Request(B+p, data=json.dumps(b).encode(), headers={"Content-Type":"application/json"})
    return json.load(urllib.request.urlopen(r, timeout=120))
det={}; subs={}
ids=[]
for n in ["nava_contracts","nava_idvs","aquianava_contracts","aquianava_idvs"]:
    ids+= [r["generated_internal_id"] for r in json.load(open(f"{OUT}/{n}.json"))]
for g in ids:
    det[g]=get(f"awards/{g}/")
    s=[]; page=1
    while True:
        d=post("subawards/",{"award_id":g,"limit":100,"page":page,"sort":"amount","order":"desc"})
        s+=d.get("results",[])
        if not d.get("page_metadata",{}).get("hasNext"): break
        page+=1
    subs[g]=s
    print(g, len(s))
json.dump(det,open(f"{OUT}/award_details.json","w"),indent=1)
json.dump(subs,open(f"{OUT}/subawards_by_prime.json","w"),indent=1)
# IDV child amounts
idva={}
for g in ids:
    if g.startswith("CONT_IDV"):
        idva[g]=get(f"idvs/amounts/{g}/")
json.dump(idva,open(f"{OUT}/idv_amounts.json","w"),indent=1)
# by agency per FY
rid="4a5ba8be-f336-2b9d-5169-fc227f96c3de-P"
cat={}
for fy in range(2016,2028):
    f={"recipient_id":rid,"time_period":[{"start_date":f"{fy-1}-10-01","end_date":f"{fy}-09-30"}]}
    cat[fy]={k:post(f"search/spending_by_category/{k}/",{"filters":f,"limit":50})["results"] for k in ["awarding_agency","awarding_subagency"]}
f={"recipient_id":rid,"time_period":[{"start_date":"2007-10-01","end_date":"2027-09-30"}]}
cat["all"]={k:post(f"search/spending_by_category/{k}/",{"filters":f,"limit":50})["results"] for k in ["awarding_agency","awarding_subagency"]}
json.dump(cat,open(f"{OUT}/by_agency_fy.json","w"),indent=1)
sot=post("search/spending_over_time/",{"group":"fiscal_year","filters":f})
json.dump(sot,open(f"{OUT}/over_time.json","w"),indent=1)
print(json.dumps(sot["results"]))
