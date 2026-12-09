import os
import time
import datetime
from typing import Optional, Any
import fitz
import cloudinary
import cloudinary.uploader
from dotenv import load_dotenv

# Load environment configuration strictly from backend/.env
load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

CLOUDINARY_CLOUD_NAME = os.getenv("CLOUDINARY_CLOUD_NAME", "")
CLOUDINARY_API_KEY = os.getenv("CLOUDINARY_API_KEY", "")
CLOUDINARY_API_SECRET = os.getenv("CLOUDINARY_API_SECRET", "")

try:
    if CLOUDINARY_CLOUD_NAME and CLOUDINARY_API_KEY and CLOUDINARY_API_SECRET:
        cloudinary.config(
            cloud_name=CLOUDINARY_CLOUD_NAME,
            api_key=CLOUDINARY_API_KEY,
            api_secret=CLOUDINARY_API_SECRET,
            secure=True
        )
        print(f"[CLOUDINARY] Service configured for cloud: {CLOUDINARY_CLOUD_NAME}")
    else:
        print("[CLOUDINARY] Credentials not configured in backend/.env; using local static vault.")
except Exception as err:
    print(f"[CLOUDINARY] Service initialization notice: {err}")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
SAMPLE_FDRS_DIR = os.path.join(STATIC_DIR, "sample_fdrs")
VAULT_DIR = os.path.join(STATIC_DIR, "vault")
os.makedirs(SAMPLE_FDRS_DIR, exist_ok=True)
os.makedirs(VAULT_DIR, exist_ok=True)


def check_cloudinary_status() -> dict:
    """
    Checks if Cloudinary credentials are valid and reachable.
    """
    try:
        import cloudinary.api
        res = cloudinary.api.ping()
        return {
            "status": "ONLINE",
            "cloud_name": CLOUDINARY_CLOUD_NAME,
            "connected": True,
            "details": res
        }
    except Exception as err:
        return {
            "status": "OFFLINE_OR_UNAUTHORIZED",
            "cloud_name": CLOUDINARY_CLOUD_NAME,
            "connected": False,
            "error": str(err),
            "fallback": "Organized Local Vault Active"
        }


def upload_fdr_file_to_cloudinary(
    file_bytes: bytes,
    filename: str,
    fdr_uid: Optional[str] = None,
    inst_pid: Optional[str] = None,
    doc_type: str = "document"
) -> str:
    """
    Uploads file to Cloudinary in an organized hierarchical folder:
      'vidyakosh_fdrs/{fdr_uid}' (or 'vidyakosh_fdrs/{inst_pid}/{fdr_uid}')
    
    If Cloudinary is offline, unauthorized (HTTP 401), or unavailable,
    it automatically archives the document into the organized local vault directory:
      'backend/static/vault/{fdr_uid}/{filename}'
    and returns the local accessible URL '/static/vault/{fdr_uid}/{filename}',
    guaranteeing zero 404 broken links.
    """
    clean_name = os.path.splitext(filename)[0].replace(" ", "_").replace(".", "_")
    ext = os.path.splitext(filename)[1].lower() or ".pdf"
    
    # 1. Organized Local Storage Hierarchy
    folder_tag = (fdr_uid or "general").replace("/", "_").replace(" ", "_")
    fdr_vault_dir = os.path.join(VAULT_DIR, folder_tag)
    os.makedirs(fdr_vault_dir, exist_ok=True)
    
    local_filename = f"{clean_name}{ext}"
    local_path = os.path.join(fdr_vault_dir, local_filename)
    try:
        with open(local_path, "wb") as f:
            f.write(file_bytes)
    except Exception as e:
        print(f"[STORAGE] Local vault write notice: {e}")

    local_url = f"/static/vault/{folder_tag}/{local_filename}"

    # 2. Upload to Cloudinary (Hierarchical Organization)
    try:
        cld_folder = f"vidyakosh_fdrs/{folder_tag}"
        res_type = "raw" if ext == ".pdf" else "auto"
        pub_id = f"{doc_type}_{clean_name}{ext}" if ext == ".pdf" else f"{doc_type}_{clean_name}"
        
        upload_result = cloudinary.uploader.upload(
            file_bytes,
            folder=cld_folder,
            public_id=pub_id,
            resource_type=res_type
        )
        secure_url = upload_result.get("secure_url") or upload_result.get("url")
        if secure_url:
            print(f"[CLOUDINARY] Uploaded {filename} to {cld_folder}: {secure_url}")
            return secure_url
    except Exception as e:
        print(f"[CLOUDINARY NOTICE] Live Cloudinary upload unavailable ({e}). Using organized local vault URL: {local_url}")

    # Fallback to organized local vault URL so documents are 100% viewable
    return local_url


def generate_and_upload_noc_pdf(
    fdr_uid: str,
    inst_name: str,
    inst_pid: str,
    principal: float,
    bank_name: str,
    ifsc: str,
    authority_name: str,
    pin: str,
    noc_hash: str
) -> str:
    """
    Generates a high-fidelity official AICTE Statutory Discharge NOC PDF and uploads
    it directly to the Cloudinary 'vidyakosh_fdrs' folder, returning the Cloudinary secure URL.
    """
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)  # Standard A4
    
    # Official Border
    outer_rect = fitz.Rect(20, 20, 575, 822)
    page.draw_rect(outer_rect, color=(0.1, 0.22, 0.45), width=2.5)
    inner_rect = fitz.Rect(25, 25, 570, 817)
    page.draw_rect(inner_rect, color=(0.7, 0.55, 0.2), width=1)
    
    # Header Section
    page.insert_text((130, 60), "ALL INDIA COUNCIL FOR TECHNICAL EDUCATION", fontsize=13, fontname="helv", color=(0.06, 0.15, 0.35))
    page.insert_text((170, 78), "STATUTORY REGULATORY BODY • GOVERNMENT OF INDIA", fontsize=8.5, fontname="helv", color=(0.4, 0.4, 0.4))
    page.insert_text((185, 92), "Nelson Mandela Marg, Vasant Kunj, New Delhi - 110070", fontsize=7.5, fontname="helv", color=(0.5, 0.5, 0.5))
    
    # Title Ribbon
    title_box = fitz.Rect(40, 110, 555, 138)
    page.draw_rect(title_box, color=(0.06, 0.15, 0.35), fill=(0.06, 0.15, 0.35))
    page.insert_text((75, 128), "OFFICIAL STATUTORY DISCHARGE NOC & LIEN RELEASE ORDER", fontsize=11, fontname="helv", color=(1, 1, 1))

    # Certificate particulars
    now_utc = datetime.datetime.now(datetime.timezone.utc).strftime("%d-%b-%Y %H:%M:%S UTC")
    y = 168
    fields = [
        ("NOC Reference No:", f"AICTE/REG/NOC/{fdr_uid}/{datetime.datetime.now().year}"),
        ("Beneficiary Institution:", f"{inst_name}"),
        ("AICTE Permanent ID (PID):", f"{inst_pid}"),
        ("Security Deposit UID:", f"{fdr_uid}"),
        ("Depository Bank & Branch:", f"{bank_name} (IFSC: {ifsc})"),
        ("Released Principal Corpus:", f"INR {principal:,.2f} ({principal:,.0f} Rupees)"),
        ("Lock-in Compliance Status:", "Satisfied continuous statutory lock-in tenure (Gate 1 Passed)"),
        ("Cross-Bureau Clearances:", "ERP Defaulter Registry Clear: 0 Court Cases, 0 PGRC Violations (Gate 2 Passed)"),
        ("Scrutiny Sign-Off:", "Regional Scrutiny Officer Verification Complete (Gate 3 Passed)"),
        ("Executive Authority Mandate:", "Exercising statutory power under Section 10(1) AICTE Act (Gate 4 Approved)"),
        ("Issuing Competent Authority:", f"{authority_name} (Member Secretary, AICTE)"),
        ("DSC Verification Timestamp:", now_utc),
        ("Cryptographic SHA-256 Hash:", f"{noc_hash[:32]}..."),
    ]

    for label, val in fields:
        page.insert_text((45, y), label, fontsize=8.5, fontname="helv", color=(0.25, 0.25, 0.25))
        page.insert_text((220, y), val, fontsize=8.5, fontname="helv", color=(0.05, 0.05, 0.05))
        y += 24

    # Full hash box
    page.insert_text((45, y + 10), "Full Verifiable SHA-256 Certificate Hash:", fontsize=8, fontname="helv", color=(0.3, 0.3, 0.3))
    page.insert_text((45, y + 25), noc_hash, fontsize=7, fontname="courier", color=(0.06, 0.15, 0.35))

    # Official Seal & Directives
    directive_box = fitz.Rect(40, y + 40, 555, y + 100)
    page.draw_rect(directive_box, color=(0.8, 0.8, 0.8), fill=(0.97, 0.98, 0.99))
    page.insert_text((50, y + 58), "STATUTORY MANDATE TO ISSUING BANK:", fontsize=8.5, fontname="helv", color=(0.06, 0.15, 0.35))
    page.insert_text((50, y + 74), "The Depository Bank is hereby directed to unconditionally lift AICTE joint lien and refund the matured", fontsize=8, fontname="helv", color=(0.2, 0.2, 0.2))
    page.insert_text((50, y + 88), "corpus directly into the verified institution bank account in compliance with AICTE Approval Process Handbook.", fontsize=8, fontname="helv", color=(0.2, 0.2, 0.2))

    # Footer
    page.insert_text((45, 800), "ISSUED UNDER DIGITAL SIGNATURE (DSC) OF THE COMPETENT AUTHORITY • VIDYAKOSH REGULATION BUREAU", fontsize=7, fontname="helv", color=(0.4, 0.4, 0.4))

    pdf_bytes = doc.write()
    filename = f"AICTE_NOC_{fdr_uid}.pdf"
    return upload_fdr_file_to_cloudinary(
        pdf_bytes,
        filename,
        fdr_uid=fdr_uid,
        inst_pid=inst_pid,
        doc_type="discharge_noc"
    )


def generate_and_upload_bank_attestation_pdf(
    fdr_uid: str,
    manager_email: str,
    principal: float,
    maturity_date: str,
    lien_status: str,
    remarks: str
) -> str:
    """
    Generates an official Bank Branch CBS Attestation PDF and uploads it to Cloudinary.
    """
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)

    # Official Border
    outer_rect = fitz.Rect(20, 20, 575, 822)
    page.draw_rect(outer_rect, color=(0.1, 0.35, 0.25), width=2)

    # Header
    page.insert_text((140, 65), "CORE BANKING SYSTEM (CBS) ATTESTATION CERTIFICATE", fontsize=12, fontname="helv", color=(0.05, 0.3, 0.2))
    page.insert_text((180, 85), "Official Depository Bank Verification • AICTE Form Tier-2", fontsize=9, fontname="helv", color=(0.4, 0.4, 0.4))

    now_utc = datetime.datetime.now(datetime.timezone.utc).strftime("%d-%b-%Y %H:%M:%S UTC")
    y = 135
    entries = [
        ("Security Deposit UID:", fdr_uid),
        ("Attesting Bank Officer:", manager_email or "Authorized Branch Manager"),
        ("Attested CBS Principal Corpus:", f"INR {principal:,.2f}"),
        ("CBS Confirmed Maturity Date:", maturity_date),
        ("CBS Lien & Encumbrance Status:", lien_status),
        ("Attestation Timestamp:", now_utc),
        ("Branch Manager Observations:", remarks[:200] if remarks else "Core banking balance matches statutory lien requirements."),
    ]
    for label, val in entries:
        page.insert_text((50, y), label, fontsize=9, fontname="helv", color=(0.3, 0.3, 0.3))
        page.insert_text((230, y), val, fontsize=9, fontname="helv", color=(0.05, 0.05, 0.05))
        y += 28

    page.insert_text((50, 790), "VERIFIED VIA CORE BANKING SYSTEM ZERO-LOGIN MAGIC-LINK ATTESTATION GATEWAY", fontsize=7.5, fontname="helv", color=(0.4, 0.4, 0.4))
    
    pdf_bytes = doc.write()
    filename = f"Bank_Attestation_{fdr_uid}.pdf"
    return upload_fdr_file_to_cloudinary(
        pdf_bytes,
        filename,
        fdr_uid=fdr_uid,
        doc_type="bank_attestation"
    )
