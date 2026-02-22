from flask import Flask, render_template_string, request, redirect, url_for
from flask_sqlalchemy import SQLAlchemy
from decimal import Decimal
from datetime import datetime, date
import re, json
import urllib.parse as url
from flask_cors import CORS
from flask import Flask, render_template_string, request, redirect, url_for, jsonify
from flask import jsonify

app = Flask(__name__)
app.config["SECRET_KEY"] = "dev"
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///app.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
CORS(app, resources={r"/api/*": {"origins": "*"}})
db = SQLAlchemy(app)

# ----------------------
# Models
# ----------------------
class Tenant(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    address = db.Column(db.String(255), nullable=False)
    whatsapp = db.Column(db.String(32), nullable=False)

    # kept for compatibility
    rent_amount = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    rent_due_date = db.Column(db.Date, nullable=True)
    paid = db.Column(db.Boolean, nullable=False, default=False)

    expenses = db.relationship("Expense", backref="tenant", cascade="all, delete-orphan")
    statements = db.relationship("Statement", backref="tenant", cascade="all, delete-orphan")

    def total(self):
        total_exp = sum([float(e.amount or 0) for e in self.expenses])
        return float(self.rent_amount or 0) + total_exp

class Expense(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, db.ForeignKey("tenant.id"), nullable=False)
    label = db.Column(db.String(120), nullable=False)
    amount = db.Column(db.Numeric(10, 2), nullable=False, default=0)

class Statement(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, db.ForeignKey("tenant.id"), nullable=False)

    period = db.Column(db.Date, nullable=False)                  # first of month
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    rent_amount = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    expenses_json = db.Column(db.Text, nullable=False, default="[]")
    total = db.Column(db.Numeric(10, 2), nullable=False, default=0)

    message = db.Column(db.Text, nullable=False)
    paid = db.Column(db.Boolean, nullable=False, default=False)
    paid_amount = db.Column(db.Numeric(10, 2))
    paid_date = db.Column(db.Date)

    # per-statement due date
    due_date = db.Column(db.Date)

# ----------------------
# Helpers
# ----------------------
def normalize_msisdn(raw: str, default_country="27") -> str:
    digits = re.sub(r"\D", "", raw or "")
    if digits.startswith("0"):
        return default_country + digits[1:]
    return digits

def wa_link(msisdn: str, message: str) -> str:
    return f"https://wa.me/{normalize_msisdn(msisdn)}?text={url.quote(message)}"

def fmt_date(d: date | None) -> str:
    return d.strftime("%d/%m/%Y") if d else "—"

def fmt_month(d: date) -> str:
    return d.strftime("%b %Y")

def parse_iso_date(s: str | None) -> date | None:
    if not s:
        return None
    return datetime.strptime(s, "%Y-%m-%d").date()

def month_start(dt: date | None = None) -> date:
    dt = dt or date.today()
    return dt.replace(day=1)

def tenant_to_dict(t: "Tenant"):
    return {
        "id": t.id,
        "name": t.name,
        "address": t.address,
        "whatsapp": t.whatsapp,
    }

def statement_to_dict(s: "Statement"):
    exps = []
    try:
        exps = json.loads(s.expenses_json or "[]")
    except Exception:
        pass
    return {
        "id": s.id,
        "tenant_id": s.tenant_id,
        "period": s.period.isoformat(),
        "due_date": s.due_date.isoformat() if s.due_date else None,
        "created_at": s.created_at.isoformat(),
        "rent_amount": float(s.rent_amount or 0),
        "expenses": exps,
        "total": float(s.total or 0),
        "message": s.message,
        "paid": bool(s.paid),
        "paid_amount": (float(s.paid_amount) if s.paid_amount is not None else None),
        "paid_date": s.paid_date.isoformat() if s.paid_date else None,
    }


# ----------------------
# Base template
# ----------------------
BASE = """
<!doctype html>
<title>Property WhatsApp</title>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<style>
body{font:16px/1.4 system-ui,Segoe UI,Roboto,Arial;margin:0;background:#0c0c0c;color:#f2f2f2}
a,button,input,textarea,select{color:#f2f2f2}
.nav{padding:12px 16px;border-bottom:1px solid #222;position:sticky;top:0;background:#111}
.nav a{margin-right:12px;text-decoration:none}
.container{max-width:1100px;margin:24px auto;padding:0 16px}
table{width:100%;border-collapse:collapse}
th,td{border-bottom:1px solid #222;padding:8px;text-align:left;vertical-align:top}
input,select,textarea{background:#111;border:1px solid #333;border-radius:8px;padding:8px;width:100%}
textarea{min-height:140px}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.btn{display:inline-block;border:1px solid #a8892d;border-radius:999px;padding:8px 12px;text-decoration:none}
.btn.small{padding:4px 10px;border-radius:16px;font-size:14px}
.btn.danger{border-color:#f43f5e}
.badge{display:inline-block;padding:2px 10px;border-radius:999px;border:1px solid #333;font-size:12px}
.badge.ok{border-color:#16a34a}
.badge.warn{border-color:#f59e0b}
pre{background:#0f0f0f;border:1px dashed #333;border-radius:8px;padding:10px;white-space:pre-wrap}
.actions{display:flex;gap:8px;flex-wrap:wrap}
@media (max-width:720px){.grid2{grid-template-columns:1fr}}
</style>
<div class="nav">
  <a href="{{ url_for('home') }}">Dashboard</a>
  <a href="{{ url_for('new_tenant') }}">+ New Tenant</a>
</div>
<div class="container">
  {{ content|safe }}
</div>
"""

# Initialize DB
with app.app_context():
    db.create_all()

# ======================
# REST API (React uses these)
# ======================

# ---------- API: Tenants ----------
@app.get("/api/tenants")
def api_list_tenants():
    items = [tenant_to_dict(t) for t in Tenant.query.order_by(Tenant.name.asc())]
    return jsonify({"items": items})

@app.post("/api/tenants")
def api_create_tenant():
    data = request.get_json(force=True, silent=True) or {}
    name = (data.get("name") or "").strip()
    address = (data.get("address") or "").strip()
    whatsapp = (data.get("whatsapp") or "").strip()
    if not (name and address and whatsapp):
        return jsonify({"error": "name, address, whatsapp are required"}), 400
    t = Tenant(name=name, address=address, whatsapp=whatsapp)
    db.session.add(t); db.session.commit()
    return jsonify(tenant_to_dict(t)), 201

@app.delete("/api/tenants/<int:tenant_id>")
def api_delete_tenant(tenant_id):
    t = Tenant.query.get_or_404(tenant_id)
    db.session.delete(t); db.session.commit()
    return "", 204

def tenant_to_dict(t):
    return {"id": t.id, "name": t.name, "address": t.address, "whatsapp": t.whatsapp}

@app.get("/api/tenants/<int:tenant_id>")
def api_get_tenant(tenant_id):
    t = Tenant.query.get_or_404(tenant_id)
    return jsonify(tenant_to_dict(t))

# ---------- API: Statements ----------
@app.get("/api/tenants/<int:tenant_id>/statements")
def api_statements_for_tenant(tenant_id):
    t = Tenant.query.get_or_404(tenant_id)
    paid = request.args.get("paid")  # "true" | "false" | None
    q_from = request.args.get("from")
    q_to   = request.args.get("to")
    d_from = parse_iso_date(q_from) if q_from else None
    d_to   = parse_iso_date(q_to) if q_to else None

    q = Statement.query.filter_by(tenant_id=t.id)
    if paid in ("true", "false"):
        q = q.filter(Statement.paid == (paid == "true"))
    if d_from:
        q = q.filter(Statement.due_date.isnot(None), Statement.due_date >= d_from)
    if d_to:
        q = q.filter(Statement.due_date.isnot(None), Statement.due_date <= d_to)

    items = [statement_to_dict(s) for s in q.order_by(Statement.due_date.asc()).all()]
    return jsonify({"items": items})

@app.post("/api/tenants/<int:tenant_id>/statements")
def api_create_statement_for_tenant(tenant_id):
    t = Tenant.query.get_or_404(tenant_id)
    data = request.get_json(force=True, silent=True) or {}

    # period like "2025-11"
    period_raw = (data.get("period") or "").strip()
    if period_raw:
        y, m = period_raw.split("-")
        pdate = date(int(y), int(m), 1)
    else:
        pdate = month_start()

    rent_amount = Decimal(data.get("rent_amount") or 0)
    rent_due_date = parse_iso_date(data.get("due_date"))

    exps = data.get("expenses") or []  # [{label, amount}]
    safe_exps, total = [], float(rent_amount)
    for e in exps:
        label = (e.get("label") or "").strip()
        if not label:
            continue
        try: amt = float(Decimal(str(e.get("amount") or 0)))
        except: amt = 0.0
        safe_exps.append({"label": label, "amount": amt})
        total += amt

    message = (data.get("message") or "").strip()
    if not message:
        lines = [f"Salaam/Hi {t.name},",
                 f"This is your monthly statement (Due: {fmt_date(rent_due_date)}):",
                 f"Rent: R{float(rent_amount):.2f}"]
        for e in safe_exps:
            lines.append(f"{e['label']}: R{e['amount']:.2f}")
        lines += ["—", f"Total Due: R{total:.2f}", "Please pay by the due date. Shukran/Thanks!"]
        message = "\n".join(lines)

    s = Statement(
        tenant_id=t.id,
        period=pdate,
        rent_amount=rent_amount,
        expenses_json=json.dumps(safe_exps),
        total=Decimal(f"{total:.2f}"),
        message=message,
        paid=False,
        due_date=rent_due_date,
    )
    db.session.add(s); db.session.commit()
    return jsonify(statement_to_dict(s)), 201

@app.post("/api/statements/<int:statement_id>/paid")
def api_mark_paid(statement_id):
    s = Statement.query.get_or_404(statement_id)
    data = request.get_json(force=True, silent=True) or {}
    amt = data.get("paid_amount")
    dt = data.get("paid_date")
    try: s.paid_amount = Decimal(amt) if amt is not None else None
    except: s.paid_amount = None
    s.paid_date = parse_iso_date(dt) if dt else date.today()
    s.paid = True
    db.session.commit()
    return jsonify(statement_to_dict(s))

@app.post("/api/statements/<int:statement_id>/unpaid")
def api_mark_unpaid(statement_id):
    s = Statement.query.get_or_404(statement_id)
    s.paid = False; s.paid_amount = None; s.paid_date = None
    db.session.commit()
    return jsonify(statement_to_dict(s))

@app.delete("/api/statements/<int:statement_id>")
def api_delete_statement(statement_id):
    s = Statement.query.get_or_404(statement_id)
    db.session.delete(s); db.session.commit()
    return "", 204

def statement_to_dict(s):
    return {
        "id": s.id,
        "due_date": s.due_date.isoformat() if s.due_date else None,
        "total": float(s.total or 0),
        "paid": bool(s.paid),
        "paid_amount": float(s.paid_amount or 0) if s.paid_amount is not None else None,
        "paid_date": s.paid_date.isoformat() if s.paid_date else None,
    }

@app.get("/api/tenants/<int:tenant_id>/statements")
def api_get_statements_for_tenant(tenant_id):
    Tenant.query.get_or_404(tenant_id)  # 404 if tenant doesn’t exist
    q = Statement.query.filter_by(tenant_id=tenant_id)

    paid = request.args.get("paid")
    if paid is not None:
        p = paid.lower()
        if p in ("1", "true", "yes"): q = q.filter(Statement.paid.is_(True))
        elif p in ("0", "false", "no"): q = q.filter(Statement.paid.is_(False))

    from_s = request.args.get("from")
    to_s   = request.args.get("to")
    if from_s: q = q.filter(Statement.due_date >= parse_iso_date(from_s))
    if to_s:   q = q.filter(Statement.due_date <= parse_iso_date(to_s))

    q = q.order_by(Statement.due_date.desc(), Statement.created_at.desc())
    return jsonify({"items": [statement_to_dict(s) for s in q.all()]})


# ----------------------
# Dashboard 
# ----------------------
@app.get("/")
def home():
    tenants = Tenant.query.order_by(Tenant.name.asc()).all()
    this_month = month_start()
    monthly_statements = Statement.query.filter_by(period=this_month).all()
    monthly_total = sum(float(s.total or 0) for s in monthly_statements)

    page = render_template_string("""
      <h1>Dashboard</h1>
      <p>Total monthly across all tenants: <b>R{{ '%.2f'|format(monthly_total) }}</b></p>

      <table>
        <thead>
          <tr>
            <th>Name</th><th>Address</th><th style="width:320px">Actions</th>
          </tr>
        </thead>
        <tbody>
        {% for t in tenants %}
          <tr>
            <td><a href="{{ url_for('view_tenant', tenant_id=t.id) }}">{{ t.name }}</a></td>
            <td>{{ t.address }}</td>
            <td class="actions">
              <a class="btn small" href="{{ url_for('view_tenant', tenant_id=t.id) }}">Manage</a>
              <a class="btn small" href="{{ url_for('new_statement_for_tenant', tenant_id=t.id) }}">Create Statement</a>
              <form method="post" action="{{ url_for('delete_tenant', tenant_id=t.id) }}" onsubmit="return confirm('Delete this tenant and all statements?');" style="display:inline">
                <button class="btn small danger" type="submit">Delete Tenant</button>
              </form>
            </td>
          </tr>
        {% else %}
          <tr><td colspan="3">No tenants yet.</td></tr>
        {% endfor %}
        </tbody>
      </table>
    """, tenants=tenants, monthly_total=monthly_total)
    return render_template_string(BASE, content=page)

# ----------------------
# Create / Edit tenant 
# ----------------------
TENANT_MINIMAL_FORM = """
  <div class="grid2">
    <label>Name<input name="name" value="{{ val('name') }}" required></label>
    <label>Address<input name="address" value="{{ val('address') }}" required></label>
    <label>WhatsApp<input name="whatsapp" placeholder="e.g. 0821234567" value="{{ val('whatsapp') }}" required></label>
  </div>
  <p style="opacity:.8;font-size:14px;margin-top:8px">
    You will set rent, due date, and expenses when creating each monthly statement.
  </p>
"""

def _save_tenant_from_form(t: Tenant | None = None) -> Tenant:
    f = request.form
    if t is None:
        t = Tenant()
        db.session.add(t)
    t.name = (f.get("name") or "").strip()
    t.address = (f.get("address") or "").strip()
    t.whatsapp = (f.get("whatsapp") or "").strip()
    db.session.commit()
    return t

def _val_for(tenant: Tenant | None, key: str, default=""):
    if tenant is None:
        return default
    return getattr(tenant, key, default)

@app.route("/tenant/new", methods=["GET", "POST"])
def new_tenant():
    if request.method == "POST":
        t = _save_tenant_from_form(None)
        return redirect(url_for("view_tenant", tenant_id=t.id))
    page = render_template_string(f"""
        <h1>New Tenant</h1>
        <form method="post" class="form">
          {TENANT_MINIMAL_FORM}
          <p><button class="btn" type="submit">Save</button></p>
        </form>
    """, val=lambda k, d="": _val_for(None, k, d))
    return render_template_string(BASE, content=page)

@app.route("/tenant/<int:tenant_id>/edit", methods=["GET", "POST"])
def edit_tenant(tenant_id):
    t = Tenant.query.get_or_404(tenant_id)
    if request.method == "POST":
        _save_tenant_from_form(t)
        return redirect(url_for("view_tenant", tenant_id=t.id))
    page = render_template_string(f"""
        <h1>Edit Tenant</h1>
        <form method="post" class="form">
          {TENANT_MINIMAL_FORM}
          <p><button class="btn" type="submit">Save</button>
             <a class="btn" href="{{{{ url_for('view_tenant', tenant_id=t.id) }}}}">Cancel</a></p>
        </form>
    """, t=t, val=lambda k, d="": _val_for(t, k, d))
    return render_template_string(BASE, content=page)

# ----------------------
# Delete tenant
# ----------------------
@app.post("/tenant/<int:tenant_id>/delete")
def delete_tenant(tenant_id):
    t = Tenant.query.get_or_404(tenant_id)
    db.session.delete(t); db.session.commit()
    return redirect(url_for("home"))

# ----------------------
# Tenant page 
# ----------------------
@app.get("/tenant/<int:tenant_id>")
def view_tenant(tenant_id):
    t = Tenant.query.get_or_404(tenant_id)

    # Only fetch UNPAID statements for this tenant
    stmts = (Statement.query
             .filter_by(tenant_id=t.id, paid=False)
             .order_by(Statement.due_date.asc(), Statement.created_at.desc())
             .all())

    page = render_template_string("""
        <h1>{{ t.name }}</h1>
        <p><b>Address:</b> {{ t.address }}<br>
           <b>WhatsApp:</b> {{ t.whatsapp }}</p>

        <div class="actions" style="margin:12px 0 24px 0">
          <a class="btn" href="{{ url_for('new_statement_for_tenant', tenant_id=t.id) }}">+ Create Monthly Rent Statement</a>
          <a class="btn" href="{{ url_for('tenant_history', tenant_id=t.id) }}">History</a>
          <a class="btn" href="{{ url_for('edit_tenant', tenant_id=t.id) }}">Edit Details</a>
          <a class="btn" href="{{ url_for('home') }}">← Back</a>
        </div>

        <h2>Rent Tracking / History</h2>
        <table>
          <thead>
            <tr>
              <th>Due date</th>
              <th>Status</th>
              <th>Total</th>
              <th style="width:380px">Actions</th>
            </tr>
          </thead>
          <tbody>
            {% for s in stmts %}
            <tr>
              <td>{{ fmt_date(s.due_date) }}</td>
              <td><span class="badge warn">UNPAID</span></td>
              <td>R{{ '%.2f'|format(s.total or 0) }}</td>
              <td class="actions">
                <a class="btn small" href="{{ url_for('view_statement', statement_id=s.id) }}">Open</a>
                <a class="btn small" href="{{ url_for('edit_statement', statement_id=s.id) }}">Edit Statement</a>
                <a class="btn small" href="{{ url_for('view_statement', statement_id=s.id) }}#pay">Mark Paid</a>
                <form method="post" action="{{ url_for('delete_statement', statement_id=s.id) }}" onsubmit="return confirm('Delete this statement?');">
                  <button class="btn small danger" type="submit">Delete</button>
                </form>
              </td>
            </tr>
            {% else %}
              <tr><td colspan="4">No unpaid statements. See <a href="{{ url_for('tenant_history', tenant_id=t.id) }}">History</a> for paid ones.</td></tr>
            {% endfor %}
          </tbody>
        </table>
    """, t=t, stmts=stmts, fmt_date=fmt_date)
    return render_template_string(BASE, content=page)

# ----------------------
# New monthly statement (GET/POST)
# ----------------------
STATEMENT_FORM_HTML = """
  <div class="grid2">
    <label>Period (month)<input name="period" type="month" value="{{ default_period }}"></label>
    <label>Due Date<input name="rent_due_date" type="date" value="{{ s_due }}"></label>
    <label>Rent (ZAR)<input name="rent_amount" type="number" step="0.01" value="{{ s_rent }}"></label>
  </div>

  <h3>Municipal Expenses</h3>
  <div id="expenses">
    {% for e in exps %}
      <div class="grid2 exp-row">
        <label>Label <input name="exp_label[]" value="{{ e.label }}"></label>
        <label>Amount <input name="exp_amount[]" type="number" step="0.01" value="{{ '%.2f'|format(e.amount) }}"></label>
      </div>
    {% else %}
      <div class="grid2 exp-row">
        <label>Label <input name="exp_label[]"></label>
        <label>Amount <input name="exp_amount[]" type="number" step="0.01"></label>
      </div>
    {% endfor %}
  </div>
  <p><button class="btn small" type="button" onclick="addExpense()">+ Add expense</button></p>

  <h3>WhatsApp Message (you can edit before saving)</h3>
  <textarea name="message" id="msg">{{ s_message }}</textarea>
  <div class="actions" style="margin-top:10px">
    <a id="sendBtn" class="btn" target="_blank">Send on WhatsApp</a>
    <button class="btn" type="submit">{{ submit_label }}</button>
    <a class="btn" href="{{ url_for('view_tenant', tenant_id=t.id) }}">Cancel</a>
  </div>

  <script>
    function addExpense(){
      const wrap = document.getElementById('expenses');
      const div = document.createElement('div');
      div.className = 'grid2 exp-row';
      div.innerHTML = '<label>Label <input name="exp_label[]"></label>' +
                      '<label>Amount <input name="exp_amount[]" type="number" step="0.01"></label>';
      wrap.appendChild(div);
    }

    const msg = document.getElementById('msg');
    const base = {{ base_wa|tojson }};

    function buildMessage(){
      const rent = parseFloat(document.querySelector('[name="rent_amount"]').value || 0) || 0;
      const due  = document.querySelector('[name="rent_due_date"]').value;
      const labels = Array.from(document.querySelectorAll('[name="exp_label[]"]')).map(i=>i.value.trim());
      const amounts= Array.from(document.querySelectorAll('[name="exp_amount[]"]')).map(i=>parseFloat(i.value||0)||0);

      let lines = [];
      lines.push("Salaam/Hi {{ t.name }},");
      lines.push("This is your monthly statement (Due: " + (due ? new Date(due).toLocaleDateString() : "—") + "):");
      lines.push("Rent: R" + rent.toFixed(2));
      let total = rent;
      for(let i=0;i<labels.length;i++){
        if(labels[i]){
          lines.push(labels[i] + ": R" + amounts[i].toFixed(2));
          total += amounts[i];
        }
      }
      lines.push("—");
      lines.push("Total Due: R" + total.toFixed(2));
      lines.push("Please pay by the due date. Shukran/Thanks!");
      return lines.join("\\n");
    }

    function updateMessage(){
      if(!msg.dataset.touched){ msg.value = buildMessage(); }
      updateWa();
    }
    function updateWa(){
      const link = base + encodeURIComponent(msg.value || "");
      document.getElementById('sendBtn').href = link;
    }
    msg.addEventListener('input', ()=>{ msg.dataset.touched = "1"; updateWa(); });
    document.addEventListener('input', (e)=>{
      if(e.target.closest('#expenses') || ['rent_amount','rent_due_date'].includes(e.target.name)){
        msg.dataset.touched || (msg.value = buildMessage());
        updateWa();
      }
    });
    updateMessage();
  </script>
"""

@app.get("/tenant/<int:tenant_id>/statement/new")
def new_statement_for_tenant(tenant_id):
    t = Tenant.query.get_or_404(tenant_id)
    default_period = date.today().strftime("%Y-%m")
    base_wa = f"https://wa.me/{normalize_msisdn(t.whatsapp)}?text="
    page = render_template_string(f"""
      <h1>New Monthly Statement — {{ t.name }}</h1>
      <form method="post" action="{{{{ url_for('create_statement_for_tenant', tenant_id=t.id) }}}}">
        {STATEMENT_FORM_HTML}
      </form>
    """, t=t, default_period=default_period, base_wa=base_wa,
       s_due="", s_rent="", s_message="", exps=[], submit_label="Save Statement")
    return render_template_string(BASE, content=page)

@app.post("/tenant/<int:tenant_id>/statement/new")
def create_statement_for_tenant(tenant_id):
    t = Tenant.query.get_or_404(tenant_id)

    period_raw = (request.form.get("period") or "").strip()
    if period_raw:
        y, m = period_raw.split("-")
        pdate = date(int(y), int(m), 1)
    else:
        pdate = month_start()

    rent_amount = Decimal(request.form.get("rent_amount") or 0)
    rent_due_date = parse_iso_date(request.form.get("rent_due_date"))

    labels = request.form.getlist("exp_label[]")
    amounts = request.form.getlist("exp_amount[]")
    exps, total = [], float(rent_amount)
    for lbl, amt in zip(labels, amounts):
        lbl = (lbl or "").strip()
        if not lbl:
            continue
        try:
            val = float(Decimal(amt or "0"))
        except Exception:
            val = 0.0
        exps.append({"label": lbl, "amount": val})
        total += val

    message = (request.form.get("message") or "").strip()
    if not message:
        lines = [f"Salaam/Hi {t.name},",
                 f"This is your monthly statement (Due: {fmt_date(rent_due_date)}):",
                 f"Rent: R{float(rent_amount):.2f}"]
        for e in exps:
            lines.append(f"{e['label']}: R{e['amount']:.2f}")
        lines += ["—", f"Total Due: R{total:.2f}", "Please pay by the due date. Shukran/Thanks!"]
        message = "\n".join(lines)

    stmt = Statement(
        tenant_id=t.id,
        period=pdate,
        created_at=datetime.utcnow(),
        rent_amount=rent_amount,
        expenses_json=json.dumps(exps),
        total=Decimal(f"{total:.2f}"),
        message=message,
        paid=False,
        due_date=rent_due_date,
    )
    db.session.add(stmt); db.session.commit()
    return redirect(url_for("view_tenant", tenant_id=t.id))

# ----------------------
# Edit existing statement (GET/POST)
# ----------------------
@app.get("/statements/<int:statement_id>/edit")
def edit_statement(statement_id):
    s = Statement.query.get_or_404(statement_id)
    t = Tenant.query.get_or_404(s.tenant_id)
    default_period = s.period.strftime("%Y-%m")
    exps = []
    try:
        for e in json.loads(s.expenses_json or "[]"):
            exps.append(type("E", (), {"label": e.get("label",""), "amount": e.get("amount",0.0)}))
    except Exception:
        pass

    base_wa = f"https://wa.me/{normalize_msisdn(t.whatsapp)}?text="
    page = render_template_string(f"""
      <h1>Edit Statement — {{ t.name }}</h1>
      <form method="post" action="{{{{ url_for('update_statement', statement_id=s.id) }}}}">
        {STATEMENT_FORM_HTML}
      </form>
    """, t=t, s=s, default_period=default_period, base_wa=base_wa,
       s_due=s.due_date.strftime("%Y-%m-%d") if s.due_date else "",
       s_rent=f"{float(s.rent_amount or 0):.2f}",
       s_message=s.message, exps=exps, submit_label="Update Statement")
    return render_template_string(BASE, content=page)

@app.post("/statements/<int:statement_id>/edit")
def update_statement(statement_id):
    s = Statement.query.get_or_404(statement_id)
    t = Tenant.query.get_or_404(s.tenant_id)

    period_raw = (request.form.get("period") or "").strip()
    if period_raw:
        y, m = period_raw.split("-")
        s.period = date(int(y), int(m), 1)

    s.rent_amount = Decimal(request.form.get("rent_amount") or 0)
    s.due_date = parse_iso_date(request.form.get("rent_due_date"))

    labels = request.form.getlist("exp_label[]")
    amounts = request.form.getlist("exp_amount[]")
    exps, total = [], float(s.rent_amount or 0)
    for lbl, amt in zip(labels, amounts):
        lbl = (lbl or "").strip()
        if not lbl:
            continue
        try:
            val = float(Decimal(amt or "0"))
        except Exception:
            val = 0.0
        exps.append({"label": lbl, "amount": val})
        total += val
    s.expenses_json = json.dumps(exps)
    s.total = Decimal(f"{total:.2f}")

    message = (request.form.get("message") or "").strip()
    if message:
        s.message = message

    db.session.commit()
    return redirect(url_for("view_statement", statement_id=s.id))

# ----------------------
# Statement detail + Payment 
# ----------------------
@app.get("/statements/<int:statement_id>")
def view_statement(statement_id):
    s = Statement.query.get_or_404(statement_id)
    t = Tenant.query.get_or_404(s.tenant_id)
    try:
        exps = json.loads(s.expenses_json or "[]")
    except Exception:
        exps = []
    base_wa = f"https://wa.me/{normalize_msisdn(t.whatsapp)}?text="

    page = render_template_string("""
      <h1>{{ t.name }} — {{ fmt_month(s.period) }} Statement</h1>
      <p>
        <b>Created:</b> {{ s.created_at.strftime("%Y-%m-%d %H:%M
          ") }} |
        <b>Status:</b> {% if s.paid %}<span class="badge ok">PAID</span>{% else %}<span class="badge warn">UNPAID</span>{% endif %}<br>
        <b>Due date:</b> {{ fmt_date(s.due_date) }}
      </p>

      <h3>Breakdown</h3>
      <ul>
        <li>Rent: R{{ '%.2f'|format(s.rent_amount or 0) }}</li>
        {% for e in exps %}
          <li>{{ e.label }} — R{{ '%.2f'|format(e.amount) }}</li>
        {% endfor %}
      </ul>
      <h2>Total: R{{ '%.2f'|format(s.total or 0) }}</h2>

      <h3>Message Snapshot</h3>
      <textarea id="msg" readonly>{{ s.message }}</textarea>
      <p class="actions">
        <a id="sendBtn" class="btn" target="_blank">Send on WhatsApp</a>
        <a class="btn" href="{{ url_for('tenant_history', tenant_id=t.id) }}">History</a>
        <a class="btn" href="{{ url_for('view_tenant', tenant_id=t.id) }}">← Back to {{ t.name }}</a>
      </p>

      <script>
        const btn = document.getElementById('sendBtn');
        const ta  = document.getElementById('msg');
        const base = {{ base_wa|tojson }};
        function updateLink(){ btn.href = base + encodeURIComponent(ta.value || ""); }
        updateLink();
      </script>

      <h3 id="pay" style="margin-top:28px">Payment</h3>
      <form method="post" action="{{ url_for('statement_mark_paid', statement_id=s.id) }}" class="grid2">
        <label>Amount Paid (ZAR)
          <input name="paid_amount" type="number" step="0.01" value="{{ s.paid_amount or '' }}">
        </label>
        <label>Paid Date
          <input name="paid_date" type="date" value="{{ s.paid_date.strftime('%Y-%m-%d') if s.paid_date else '' }}">
        </label>
        <div>
          {% if s.paid %}
            <button class="btn" type="submit">Update Payment</button>
          {% else %}
            <button class="btn" type="submit">Mark as Paid</button>
          {% endif %}
        </div>
      </form>
      {% if s.paid %}
      <form method="post" action="{{ url_for('statement_mark_unpaid', statement_id=s.id) }}" style="margin-top:12px">
        <button class="btn danger" type="submit">Mark Unpaid</button>
      </form>
      {% endif %}
    """, s=s, t=t, exps=exps, fmt_month=fmt_month, fmt_date=fmt_date, base_wa=base_wa)
    return render_template_string(BASE, content=page)

# mark paid / unpaid / delete
@app.post("/statements/<int:statement_id>/paid")
def statement_mark_paid(statement_id):
    s = Statement.query.get_or_404(statement_id)
    amt_raw = (request.form.get("paid_amount") or "").strip()
    date_raw = (request.form.get("paid_date") or "").strip()
    try:
        s.paid_amount = Decimal(amt_raw) if amt_raw else None
    except Exception:
        s.paid_amount = None
    s.paid_date = parse_iso_date(date_raw) if date_raw else date.today()
    s.paid = True
    db.session.commit()
    return redirect(url_for("view_statement", statement_id=s.id))

@app.post("/statements/<int:statement_id>/unpaid")
def statement_mark_unpaid(statement_id):
    s = Statement.query.get_or_404(statement_id)
    s.paid = False
    s.paid_amount = None
    s.paid_date = None
    db.session.commit()
    return redirect(url_for("view_statement", statement_id=s.id))

@app.post("/statements/<int:statement_id>/delete")
def delete_statement(statement_id):
    s = Statement.query.get_or_404(statement_id)
    tenant_id = s.tenant_id
    db.session.delete(s)
    db.session.commit()
    return redirect(url_for("view_tenant", tenant_id=tenant_id))

# ----------------------
# Tenant History 
# ----------------------
@app.get("/tenant/<int:tenant_id>/history")
def tenant_history(tenant_id):
    t = Tenant.query.get_or_404(tenant_id)
    q_from = request.args.get("from")  # YYYY-MM-DD
    q_to   = request.args.get("to")    # YYYY-MM-DD
    d_from = parse_iso_date(q_from) if q_from else None
    d_to   = parse_iso_date(q_to) if q_to else None

    q = Statement.query.filter_by(tenant_id=t.id)
    if d_from:
        q = q.filter(Statement.due_date.isnot(None), Statement.due_date >= d_from)
    if d_to:
        q = q.filter(Statement.due_date.isnot(None), Statement.due_date <= d_to)

    stmts = q.order_by(Statement.period.desc(), Statement.created_at.desc()).all()

    page = render_template_string("""
      <h1>{{ t.name }} — History</h1>

      <form method="get" class="grid2" style="margin-bottom:12px">
        <input type="hidden" name="tenant_id" value="{{ t.id }}">
        <label>From
          <input type="date" name="from" value="{{ request.args.get('from','') }}">
        </label>
        <label>To
          <input type="date" name="to" value="{{ request.args.get('to','') }}">
        </label>
        <div>
          <button class="btn" type="submit">Filter</button>
          <a class="btn" href="{{ url_for('tenant_history', tenant_id=t.id) }}">Clear</a>
          <a class="btn" href="{{ url_for('view_tenant', tenant_id=t.id) }}">← Back</a>
        </div>
      </form>

      <table>
        <thead>
          <tr>
            <th>Due date</th>
            <th>Period</th>
            <th>Status</th>
            <th>Total</th>
            <th style="width:220px">Actions</th>
          </tr>
        </thead>
        <tbody>
          {% for s in stmts %}
          <tr>
            <td>{{ fmt_date(s.due_date) }}</td>
            <td>{{ fmt_month(s.period) }}</td>
            <td>
              {% if s.paid %}
                <span class="badge ok">PAID</span>
                {% if s.paid_amount %} — R{{ '%.2f'|format(s.paid_amount) }}{% endif %}
                {% if s.paid_date %} on {{ fmt_date(s.paid_date) }}{% endif %}
              {% else %}
                <span class="badge warn">UNPAID</span>
              {% endif %}
            </td>
            <td>R{{ '%.2f'|format(s.total or 0) }}</td>
            <td class="actions">
              <a class="btn small" href="{{ url_for('view_statement', statement_id=s.id) }}">Open</a>
              <a class="btn small" href="{{ url_for('edit_statement', statement_id=s.id) }}">Edit</a>
            </td>
          </tr>
          {% else %}
            <tr><td colspan="5">No statements found for this range.</td></tr>
          {% endfor %}
        </tbody>
      </table>
    """, t=t, stmts=stmts, fmt_month=fmt_month, fmt_date=fmt_date)
    return render_template_string(BASE, content=page)
if __name__ == "__main__":
    app.run(debug=True)