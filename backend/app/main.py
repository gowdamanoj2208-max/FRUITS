import logging
from datetime import datetime, timezone, timedelta
from pathlib import Path
from fastapi import FastAPI, HTTPException, Depends, UploadFile, File, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, EmailStr, Field
from io import BytesIO, StringIO
import csv
from .config import settings
from .database import collection, db
from .auth import current_user, hash_password, verify_password, issue_token, new_id
from .services.inference import analyze_image, model_status

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("fruitiq")
app = FastAPI(title="FRUITIQ API", version="1.0.0", description="Visual fruit quality records. Model predictions are provided only when a trained model is installed.")
app.add_middleware(CORSMiddleware, allow_origins=[x.strip() for x in settings.cors_origins.split(",")], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

class RegisterBody(BaseModel):
    full_name: str = Field(min_length=2, max_length=80)
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
class LoginBody(BaseModel):
    email: EmailStr
    password: str
class InventoryBody(BaseModel):
    fruit_name: str = Field(min_length=2, max_length=60)
    quantity: int = Field(ge=1, le=10000)
    purchase_date: str | None = None

def json_doc(d):
    if not d: return d
    d.pop("_id", None)
    return d
def require_db():
    if db is None: raise HTTPException(503, "Database unavailable. Start MongoDB and configure MONGO_URI.")

@app.get("/api/health")
def health():
    model = model_status()
    return {"status":"ok", "database":"connected" if db is not None else "unavailable", "model": model["status"], "model_detail": model["detail"]}

@app.post("/api/auth/register")
def register(body: RegisterBody):
    require_db(); users=collection("users"); email=body.email.lower()
    if users.find_one({"email":email}): raise HTTPException(409,"An account with this email already exists")
    user={"user_id":new_id(),"full_name":body.full_name.strip(),"email":email,"password_hash":hash_password(body.password),"created_at":datetime.now(timezone.utc)}
    users.insert_one(user)
    return {"access_token":issue_token(user["user_id"]),"token_type":"bearer"}

@app.post("/api/auth/login")
def login(body: LoginBody):
    require_db(); user=collection("users").find_one({"email":body.email.lower()})
    if not user or not verify_password(body.password,user["password_hash"]): raise HTTPException(401,"Email or password is incorrect")
    return {"access_token":issue_token(user["user_id"]),"token_type":"bearer"}

@app.get("/api/auth/me")
def me(user=Depends(current_user)):
    return {"user_id":user["user_id"],"full_name":user["full_name"],"email":user["email"],"created_at":user["created_at"]}

@app.post("/api/auth/logout")
def logout(user=Depends(current_user)):
    return {"message":"Signed out. Remove the client token to end this session."}

@app.post("/api/analyze")
async def analyze(image: UploadFile=File(...), user=Depends(current_user)):
    require_db()
    if image.content_type not in {"image/jpeg","image/png","image/webp"}: raise HTTPException(415,"Upload a JPG, PNG or WEBP image")
    raw=await image.read(10*1024*1024+1)
    if len(raw)>10*1024*1024: raise HTTPException(413,"Image exceeds the 10 MB limit")
    if len(raw)<16: raise HTTPException(400,"Image file is empty or invalid")
    outcome=analyze_image(raw)
    if outcome.get("status")=="unavailable":
        raise HTTPException(503,outcome.get("detail") or "Model unavailable. No prediction was generated.")
    scan={"scan_id":new_id(),"user_id":user["user_id"],"fruit_name":outcome["fruit_name"],"quality":outcome["quality"],"freshness_score":outcome.get("freshness_score"),"ripeness":outcome.get("ripeness"),"defects":outcome.get("defects",[]),"confidence":outcome["confidence"],"identity_confidence":outcome.get("identity_confidence"),"identity_model_version":outcome.get("identity_model_version"),"scanned_at":datetime.now(timezone.utc),"model_version":outcome.get("model_version"),"model_scope":outcome.get("model_scope")}
    collection("scans").insert_one(scan)
    return json_doc(scan)

@app.get("/api/scans")
def scans(page:int=Query(1,ge=1),limit:int=Query(50,ge=1,le=100),user=Depends(current_user)):
    c=collection("scans"); q={"user_id":user["user_id"]}; total=c.count_documents(q)
    items=[json_doc(x) for x in c.find(q).sort("scanned_at",-1).skip((page-1)*limit).limit(limit)]
    return {"items":items,"page":page,"limit":limit,"total":total}

@app.get("/api/scans/{scan_id}")
def get_scan(scan_id:str,user=Depends(current_user)):
    d=collection("scans").find_one({"scan_id":scan_id,"user_id":user["user_id"]})
    if not d: raise HTTPException(404,"Scan not found")
    return json_doc(d)

@app.delete("/api/scans/{scan_id}")
def delete_scan(scan_id:str,user=Depends(current_user)):
    r=collection("scans").delete_one({"scan_id":scan_id,"user_id":user["user_id"]})
    if not r.deleted_count: raise HTTPException(404,"Scan not found")
    return {"deleted":True}

@app.get("/api/dashboard/stats")
def dashboard_stats(user=Depends(current_user)):
    c=collection("scans"); uid=user["user_id"]; docs=list(c.find({"user_id":uid},{"quality":1,"freshness_score":1,"scanned_at":1,"fruit_name":1,"_id":0}))
    qs=[str(x.get("quality","")).lower() for x in docs]; scores=[x["freshness_score"] for x in docs if isinstance(x.get("freshness_score"),(int,float))]
    now=datetime.now(timezone.utc); days=[(now-timedelta(days=6-i)).date() for i in range(7)]; weekly=[]
    for d in days:
        n=sum(1 for x in docs if x.get("scanned_at") and x["scanned_at"].date()==d); weekly.append({"name":d.strftime("%a"),"value":n})
    return {"total_scans":len(docs),"fresh_scans":sum("fresh" in q for q in qs),"good_scans":sum(q in ("good","premium") for q in qs),"rotten_scans":sum(q in ("poor","rotten","damaged") for q in qs),"unclassified_scans":sum(not q for q in qs),"average_freshness":sum(scores)/len(scores) if scores else None,"weekly_scans":weekly,"fruit_categories":{k:sum(1 for x in docs if x.get("fruit_name")==k) for k in sorted({x.get("fruit_name") for x in docs if x.get("fruit_name")})}}

@app.get("/api/dashboard/analytics")
def analytics(user=Depends(current_user)):
    return dashboard_stats(user)

@app.post("/api/inventory")
def create_inventory(body:InventoryBody,user=Depends(current_user)):
    doc={"inventory_id":new_id(),"user_id":user["user_id"],**body.model_dump(),"created_at":datetime.now(timezone.utc),"latest_scan_id":None}
    collection("inventory").insert_one(doc);return json_doc(doc)

@app.get("/api/inventory")
def list_inventory(user=Depends(current_user)):
    return {"items":[json_doc(x) for x in collection("inventory").find({"user_id":user["user_id"]}).sort("created_at",-1)]}

@app.get("/api/inventory/{item_id}")
def get_inventory(item_id:str,user=Depends(current_user)):
    d=collection("inventory").find_one({"inventory_id":item_id,"user_id":user["user_id"]})
    if not d: raise HTTPException(404,"Inventory item not found")
    return json_doc(d)

@app.put("/api/inventory/{item_id}")
def update_inventory(item_id:str,body:InventoryBody,user=Depends(current_user)):
    r=collection("inventory").update_one({"inventory_id":item_id,"user_id":user["user_id"]},{"$set":body.model_dump()})
    if not r.matched_count: raise HTTPException(404,"Inventory item not found")
    return get_inventory(item_id,user)

@app.delete("/api/inventory/{item_id}")
def delete_inventory(item_id:str,user=Depends(current_user)):
    r=collection("inventory").delete_one({"inventory_id":item_id,"user_id":user["user_id"]})
    if not r.deleted_count: raise HTTPException(404,"Inventory item not found")
    return {"deleted":True}

@app.post("/api/passports")
def create_passport(body:dict,user=Depends(current_user)):
    require_db(); scan_id=body.get("scan_id");scan=collection("scans").find_one({"scan_id":scan_id,"user_id":user["user_id"]})
    if not scan: raise HTTPException(404,"A scan belonging to your account is required")
    p=collection("fruit_passports").find_one({"user_id":user["user_id"],"passport_id":body.get("passport_id")}) if body.get("passport_id") else None
    if p:
        collection("fruit_passports").update_one({"passport_id":p["passport_id"]},{"$push":{"scan_history":scan_id,"quality_history":scan["quality"]}});return {"passport_id":p["passport_id"]}
    doc={"passport_id":new_id(),"user_id":user["user_id"],"fruit_name":scan["fruit_name"],"scan_history":[scan_id],"quality_history":[scan["quality"]],"created_at":datetime.now(timezone.utc)}
    collection("fruit_passports").insert_one(doc);return json_doc(doc)

@app.get("/api/passports")
def passports(user=Depends(current_user)):
    return {"items":[json_doc(x) for x in collection("fruit_passports").find({"user_id":user["user_id"]})]}

@app.get("/api/passports/{passport_id}")
def get_passport(passport_id:str,user=Depends(current_user)):
    d=collection("fruit_passports").find_one({"passport_id":passport_id,"user_id":user["user_id"]})
    if not d: raise HTTPException(404,"Passport not found")
    return json_doc(d)

@app.get("/api/reports/export/csv")
def export_csv(user=Depends(current_user)):
    output=StringIO();w=csv.writer(output);w.writerow(["scan_id","fruit_name","quality","freshness_score","ripeness","confidence","scanned_at"])
    for x in collection("scans").find({"user_id":user["user_id"]}).sort("scanned_at",-1): w.writerow([x.get(k,"") for k in ("scan_id","fruit_name","quality","freshness_score","ripeness","confidence","scanned_at")])
    return StreamingResponse(iter([output.getvalue()]),media_type="text/csv",headers={"Content-Disposition":"attachment; filename=fruitiq-scans.csv"})

@app.get("/api/reports/{scan_id}/pdf")
def report_pdf(scan_id:str,user=Depends(current_user)):
    scan=collection("scans").find_one({"scan_id":scan_id,"user_id":user["user_id"]})
    if not scan: raise HTTPException(404,"Scan not found")
    from reportlab.pdfgen import canvas
    buf=BytesIO(); c=canvas.Canvas(buf);c.setFont("Helvetica-Bold",20);c.drawString(54,780,"FRUITIQ — Visual Quality Report");c.setFont("Helvetica",11)
    y=740
    for k,label in [("fruit_name","Fruit"),("quality","Visual quality"),("freshness_score","Freshness score"),("ripeness","Ripeness"),("confidence","Model confidence"),("scanned_at","Scanned at")]:
        val=scan.get(k,"Not assessed");c.drawString(54,y,f"{label}: {val}");y-=25
    c.setFont("Helvetica-Oblique",9);c.drawString(54,650,"Visual observation only. This report is not a food safety assessment.");c.save();buf.seek(0)
    return StreamingResponse(buf,media_type="application/pdf",headers={"Content-Disposition":f"attachment; filename=fruitiq-{scan_id}.pdf"})
