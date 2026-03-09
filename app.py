import os
import json
import hashlib
import webbrowser
from datetime import datetime
import psycopg2
import psycopg2.extras
import folium
import argparse
import inspect

from PyQt5.QtCore import Qt, QDate
from PyQt5.QtWidgets import (
	QApplication, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QGroupBox,
	QLabel, QLineEdit, QSpinBox, QDoubleSpinBox, QDateEdit, QCheckBox,
	QPushButton, QComboBox, QListWidget, QListWidgetItem,
	QTableWidget, QTableWidgetItem, QMessageBox, QFileDialog,
	QInputDialog, QTabWidget, QSplitter, QScrollArea
)
from PyQt5.QtWebEngineWidgets import QWebEngineView

# ==========================
# Configuration & Globals
# ==========================
PRINT_REQUESTS=False

#==========================================================
# DB helpers
#==========================================================

def get_conn():
	return psycopg2.connect (
		database=os.getenv("VIEWBNB_DB_NAME", "l3info_17"),
		user = os.getenv("VIEWBNB_DB_USER", "l3info_17"),
		host = os.getenv("VIEWBNB_DB_HOST", "10.11.11.22"),
		password = os.getenv("VIEWBNB_DB_PASS", "L3INFO_17")
	)

def run_query(sql: str, params: list):
	if PRINT_REQUESTS:
		print(sql % tuple(params), end='\n\n')
	
	with get_conn() as conn:
		with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
			cur.execute(sql, params)
			return cur.fetchall()

def run_one(sql: str, params: list):
	rows=run_query(sql, params)
	return rows[0] if rows else None

def exec_sql(sql: str, params: list):
	if PRINT_REQUESTS:
		print(sql % tuple(params), end='\n\n')
	
	with get_conn() as conn:
		with conn.cursor() as cur:
			cur.execute(sql, params)
		conn.commit()

#==========================================================
# Account & Logging
#==========================================================

def hash(password: str) ->str:
	""" SHA256 hash for the password"""
	return hashlib.sha256(password.encode("utf-8")).hexdigest()

def find_account(username: str):
	if PRINT_REQUESTS:
		print(f"-- SQL for {inspect.currentframe().f_code.co_name} --")
	
	return run_one(
		"SELECT account_id, username, password FROM Accounts WHERE username=%s",
		[username]
	)

def create_account(username: str, password: str):
	if PRINT_REQUESTS:
		print(f"-- SQL for {inspect.currentframe().f_code.co_name} --")
	
	pwd_hash=hash(password)
	row=run_one(
		"INSERT INTO Accounts(username, password) VALUES (%s, %s) RETURNING account_id, username",
		[username, pwd_hash]
	)
	return {"user_id": int(row["account_id"]), "user_name": row["username"]}

def verify_account_password(acc_row: dict, password: str) ->bool:
	return hash(password)==acc_row["password"]

def log_event(event_type: str, account_id=None, success=None):
	if PRINT_REQUESTS:
		print(f"-- SQL for {inspect.currentframe().f_code.co_name} --")
	
	valid_type=event_type
	if event_type=='APP_OPEN':
		valid_type='OPEN'
	exec_sql(
		"INSERT INTO LoginEvent(account_id, event_type, is_success) VALUES (%s, %s, %s)",
		[account_id, valid_type, success]
	)

def save_history(account_id: int, sql_text: str, params_list: list, filters: dict):
	if PRINT_REQUESTS:
		print(f"-- SQL for {inspect.currentframe().f_code.co_name} --")
	
	payload={"filters": filters, "params": params_list}
	exec_sql(
		"INSERT INTO QueryHistory(account_id, content_sql, note) VALUES (%s, %s, %s)",
		[account_id, sql_text, json.dumps(payload)]
	)

def list_history(account_id: int, limit: int=20):
	if PRINT_REQUESTS:
		print(f"-- SQL for {inspect.currentframe().f_code.co_name} --")
	
	return run_query(
		"SELECT history_id, executed_at, note FROM QueryHistory WHERE account_id=%s ORDER BY executed_at DESC LIMIT %s",
		[account_id, limit]
	)

def list_presets(account_id: int):
	if PRINT_REQUESTS:
		print(f"-- SQL for {inspect.currentframe().f_code.co_name} --")
	
	return run_query(
		"SELECT preset_name, filter_data FROM SearchPreset WHERE account_id=%s ORDER BY preset_id DESC",
		[account_id]
	)

def save_preset(account_id: int, preset_name: str, filters: dict):
	exec_sql(
		"""INSERT INTO SearchPreset(account_id, preset_name, filter_data)
		VALUES (%s, %s, %s)
		ON CONFLICT (account_id, preset_name) DO UPDATE
		SET filter_data=EXCLUDED.filter_data""",
		[account_id, preset_name, json.dumps(filters)]
	)

#==========================================================
# Build query
#==========================================================

def days_between(start: str, end: str) ->int:
	y1, m1, d1=map(int, start.split("-"))
	y2, m2, d2=map(int, end.split("-"))
	return QDate(y1, m1, d1).daysTo(QDate(y2, m2, d2))

def build_sql(filters: dict):
	p_cte=[]
	p_select=[]
	p_dist=[]
	p_where=[]

	# choose nights from collect_filters
	nights=filters.get("nights", 1)
	use_dates=filters.get("use_dates")
	start_date=filters.get("start_date")
	end_date=filters.get("end_date")

	cte="""
WITH available_props AS (
	SELECT
		c.property_id,
		MIN(c.date) AS first_available_date,
		AVG(c.price) AS avg_calendar_price,
		COUNT(*) AS ok_days
	FROM calendar AS c
	WHERE c.available=TRUE
"""
	if use_dates:
		cte +="AND c.date>=%s AND c.date < %s\n"
		p_cte +=[start_date, end_date]
	else:
		cte +="AND c.date>=CURRENT_DATE\n"
	cte +="GROUP BY c.property_id\n"
	if use_dates:
		cte +="HAVING COUNT(*)>=%s\n"
		p_cte.append(nights)
	cte +=")\n"
	actual_nightly_price="COALESCE(ap.avg_calendar_price, p.price)"
	p_select.append(nights)
	sql_body=f"""
	SELECT
		p.property_id,
		p.name,
		p.listing_url,
		n.neighbourhood_cleansed,
		p.property_type,
		p.room_type,
		p.accommodates,
		p.bedrooms,
		p.beds,
		p.bathrooms_text,
		{actual_nightly_price} AS nightly_price,
		({actual_nightly_price} * %s) AS total_price,
		rs.review_scores_rating,
		ap.first_available_date,
		p.latitude,
		p.longitude
	FROM property AS p
	INNER JOIN available_props AS ap ON ap.property_id=p.property_id
	LEFT OUTER JOIN neighbourhood AS n ON n.neighbourhood_id=p.neighbourhood_id
	LEFT OUTER JOIN review_score AS rs ON rs.property_id=p.property_id
	LEFT OUTER JOIN stay AS st ON st.property_id=p.property_id
"""
	headers=[
		"property_id", "name", "listing_url", "property_type", "neighbourhood_cleansed", "room_type",
		"accommodates", "bedrooms", "beds", "bathrooms_text", "nightly_price", "total_price", "review_scores_rating",
		"first_available_date", "latitude", "longitude"
	]

	use_distance=filters.get("use_distance")
	center_lat=filters.get("center_lat", 0.0)
	center_lon=filters.get("center_lon", 0.0)
	maxdist = filters.get("maxdist", 0.0)
	use_distance = filters.get("use_distance")
	if use_distance:
		headers.append("dist")
		sql_body=sql_body.replace("FROM property AS p", f"""
		FROM (
			SELECT p.*, (ABS(p.latitude - %s) * 111.32 + ABS(p.longitude - %s) * 68.0) AS dist
			FROM property AS p
		) AS p
""")
		p_dist=[center_lat, center_lon]

	# filter
	where_clauses=[]
	# where
	if filters.get("where_text"):
		where_clauses.append("(n.neighbourhood ILIKE %s OR n.neighbourhood_cleansed ILIKE %s)")
		txt=f"%{filters['where_text']}%"
		p_where +=[txt, txt]
	# client
	guests=filters.get("adults", 0) + filters.get("children", 0) / 2
	if guests>0:
		where_clauses.append("p.accommodates>=%s")
		p_where.append(guests)
	# bedroom
	if filters.get("min_bedrooms", 0)>0:
		where_clauses.append("p.bedrooms>=%s")
		p_where.append(filters["min_bedrooms"])
	# bathrooms
	if filters.get("min_baths", 0)>0:
		where_clauses.append("p.bathrooms_text IS NOT NULL")
	# price
	min_p=filters.get("min_price", 0.0)
	max_p=filters.get("max_price", 0.0)
	if min_p>0:
		where_clauses.append(f"({actual_nightly_price} * %s)>=%s")
		p_where +=[nights, min_p]
	if max_p>0:
		where_clauses.append(f"({actual_nightly_price} * %s) <=%s")
		p_where +=[nights, max_p]
	# Distance
	if use_distance and maxdist>0:
		where_clauses.append("p.dist <= %s")
		p_where.append(maxdist)
	# Wheelchair
	amenities=filters.get("amenities_all", [])
	joins_sql=""
	if filters.get("wheelchair"):
		joins_sql +=" INNER JOIN amenity AS am_w ON am_w.property_id=p.property_id "
		where_clauses.append("am_w.amenity_name ILIKE %s")
		p_where.append("%wheelchair%")
	# Amenities
	if amenities:
		joins_sql +=" INNER JOIN amenity AS am_all ON am_all.property_id=p.property_id "
		ph=", ".join(["%s"] * len(amenities))
		where_clauses.append(f"am_all.amenity_name IN ({ph})")
		p_where +=amenities

	full_sql=cte + sql_body
	if joins_sql:
		full_sql +=joins_sql
	if where_clauses:
		full_sql +="\nWHERE " + " AND ".join(where_clauses)

	# Group By
	full_sql +="\nGROUP BY p.property_id, n.neighbourhood_cleansed, rs.review_scores_rating, " \
				"ap.first_available_date, ap.avg_calendar_price, p.price, p.name, p.listing_url, " \
				"p.property_type, p.room_type, p.accommodates, p.bedrooms, p.beds, p.bathrooms_text, " \
				"p.latitude, p.longitude "

	if use_distance:
		full_sql +=", p.dist "

	if amenities:
		full_sql +=f"\nHAVING COUNT(DISTINCT am_all.amenity_name)={len(amenities)}"

	# Sort
	sort_by=filters.get("sort_by")
	if sort_by=="date_of_availability":
		full_sql +="\nORDER BY ap.first_available_date ASC NULLS LAST"
	elif sort_by=="distance" and use_distance:
		full_sql +="\nORDER BY p.dist ASC NULLS LAST"
	elif sort_by=="average_score":
		full_sql +="\nORDER BY rs.review_scores_rating DESC NULLS LAST"
	else:
		full_sql +="\nORDER BY total_price ASC NULLS LAST"

	full_sql +="\nLIMIT 200"
	final_params=p_cte + p_select + p_dist + p_where
	return full_sql, final_params, headers

#==========================================================
# Map
#==========================================================

def make_map_html(rows):
	m=folium.Map(location=[52.3702, 4.8952], zoom_start=12)
	for r in rows:
		lat=r.get("latitude")
		lon=r.get("longitude")
		if lat is None or lon is None:
			continue
		name=(r.get("name") or "").strip()
		pid=r.get("property_id")
		price=r.get("total_price")
		popup=f"{name}<br>ID: {pid}<br>Price: {price}"
		folium.Marker([lat, lon], popup=popup).add_to(m)
	return m.get_root().render()

#==========================================================
# UI
#==========================================================

class LoginWindow(QWidget):
	def __init__(self):
		super().__init__()
		self.setWindowTitle("ViewBnB - Login")
		self.resize(420, 210)
		self.user=None

		root=QVBoxLayout(self)

		row=QHBoxLayout()
		row.addWidget(QLabel("Username:"))
		self.ed=QLineEdit()
		self.ed.setPlaceholderText("Choose a username")
		row.addWidget(self.ed)
		root.addLayout(row)

		prow=QHBoxLayout()
		prow.addWidget(QLabel("Password:"))
		self.ed_pass=QLineEdit()
		self.ed_pass.setEchoMode(QLineEdit.Password)
		self.ed_pass.setPlaceholderText("Password")
		prow.addWidget(self.ed_pass)
		root.addLayout(prow)

		btns=QHBoxLayout()
		self.btn_login=QPushButton("Login")
		self.btn_create=QPushButton("Create account")
		btns.addWidget(self.btn_login)
		btns.addWidget(self.btn_create)
		btns.addStretch(1)
		root.addLayout(btns)

		self.btn_login.clicked.connect(self.do_login)
		self.btn_create.clicked.connect(self.do_create)

	def do_login(self):
		name=self.ed.text().strip()
		pwd=self.ed_pass.text()

		if not name:
			QMessageBox.warning(self, "Login", "Enter username")
			return

		acc=find_account(name)
		if not acc:
			reply=QMessageBox.question(
				self, "Account Missing",
				f"Username '{name}' does not exist.\nDo you want to create a new account?",
				QMessageBox.Yes | QMessageBox.No
			)
			if reply==QMessageBox.Yes:
				# Check password for creation
				if not pwd or len(pwd) < 4:
					QMessageBox.warning(self, "Create", "Please enter a password (MINIMUM 4 chars) to create account.")
					return
				# Create and Auto Login
				try:
					u=create_account(name, pwd)
					log_event('LOGIN', int(u['user_id']), True)
					QMessageBox.information(self, "Success", f"Account created! Welcome {u['user_name']}.")
					self.user=u
					self.close()
				except Exception as e:
					QMessageBox.critical(self, "Error", str(e))
			else:
				log_event('LOGIN', None, False)
			return
		if not pwd:
			QMessageBox.warning(self, "Login", "Enter password")
			return

		ok=verify_account_password(acc, pwd)
		log_event('LOGIN', int(acc['account_id']), ok)
		if not ok:
			QMessageBox.warning(self, "Login", "Wrong password")
			return

		self.user={"user_id": int(acc['account_id']), "user_name": acc['username']}
		self.close()

	def do_create(self):
		name=self.ed.text().strip()
		pwd=self.ed_pass.text()
		if not name or len(pwd) < 4:
			QMessageBox.warning(self, "Create", "Username required, password MINIMUM 4 chars")
			return

		acc=find_account(name)
		if acc:
			QMessageBox.warning(self, "Create", "Account already exists.")
			return

		u=create_account(name, pwd)
		log_event('LOGIN', int(u['user_id']), True)
		QMessageBox.information(self, "Create", f"Created account {u['user_name']} (id={u['user_id']})")
		self.user=u
		self.close()

class SearchTab(QWidget):
	def __init__(self, user, where_suggestions, all_amenities):
		super().__init__()
		self.user=user
		self.where_suggestions=where_suggestions
		self.all_amenities=all_amenities
		self.last_sql=""
		self.last_params=[]
		self.headers=[]
		
		# UI layout
		root=QHBoxLayout(self)
		split=QSplitter(Qt.Horizontal)
		scroll_left = QScrollArea()
		scroll_left.setWidgetResizable(True)
		scroll_left.setFrameShape(QScrollArea.NoFrame)
		left=QWidget()
		left_layout=QVBoxLayout(left)
		box=QGroupBox("Search filters")
		grid=QGridLayout(box)
		r=-1
		
		# WHERE
		r +=1
		grid.addWidget(QLabel("Where:"), r, 0)
		self.cb_where=QComboBox()
		self.cb_where.setEditable(True)
		self.cb_where.addItem("")
		for w in self.where_suggestions:
			self.cb_where.addItem(w)
		grid.addWidget(self.cb_where, r, 1, 1, 3)
		
		# DATES
		r +=1
		self.chk_dates=QCheckBox("Use dates")
		grid.addWidget(self.chk_dates, r, 0)
		self.date_start=QDateEdit()
		self.date_start.setCalendarPopup(True)
		self.date_start.setDate(QDate.currentDate())
		grid.addWidget(self.date_start, r, 1)
		self.date_end=QDateEdit()
		self.date_end.setCalendarPopup(True)
		self.date_end.setDate(QDate.currentDate().addDays(1))
		grid.addWidget(self.date_end, r, 2, 1, 2)
		
		# WHO
		r +=1
		grid.addWidget(QLabel("Adults:"), r, 0)
		self.spin_adults=QSpinBox()
		self.spin_adults.setRange(0, 50)
		self.spin_adults.setValue(1)
		grid.addWidget(self.spin_adults, r, 1)
		grid.addWidget(QLabel("Children:"), r, 2)
		self.spin_children=QSpinBox()
		self.spin_children.setRange(0, 50)
		grid.addWidget(self.spin_children, r, 3)
		
		# MIN bedrooms / baths
		r +=1
		grid.addWidget(QLabel("Min bedrooms:"), r, 0)
		self.spin_bedrooms=QSpinBox()
		self.spin_bedrooms.setRange(0, 50)
		grid.addWidget(self.spin_bedrooms, r, 1)
		grid.addWidget(QLabel("Min baths:"), r, 2)
		self.spin_baths=QDoubleSpinBox()
		self.spin_baths.setRange(0, 50)
		self.spin_baths.setDecimals(1)
		grid.addWidget(self.spin_baths, r, 3)
		
		# PRICE
		r +=1
		grid.addWidget(QLabel("Min price:"), r, 0)
		self.spin_min_price=QDoubleSpinBox()
		self.spin_min_price.setRange(0, 100000)
		self.spin_min_price.setDecimals(2)
		grid.addWidget(self.spin_min_price, r, 1)
		grid.addWidget(QLabel("Max price:"), r, 2)
		self.spin_max_price=QDoubleSpinBox()
		self.spin_max_price.setRange(0, 100000)
		self.spin_max_price.setDecimals(2)
		grid.addWidget(self.spin_max_price, r, 3)
		
		# Wheelchair
		r +=1
		self.chk_wheel=QCheckBox("Wheelchair")
		grid.addWidget(self.chk_wheel, r, 0)
		
		# Distance
		self.chk_dist=QCheckBox("Use distance")
		grid.addWidget(self.chk_dist, r, 1)
		self.spin_lat=QDoubleSpinBox()
		self.spin_lat.setRange(-90, 90)
		self.spin_lat.setDecimals(6)
		self.spin_lon=QDoubleSpinBox()
		self.spin_lon.setRange(-180, 180)
		self.spin_lon.setDecimals(6)
		self.spin_maxdist=QDoubleSpinBox()
		self.spin_maxdist.setRange(0, 1e9)
		self.spin_maxdist.setDecimals(6)
		grid.addWidget(QLabel("Lat:"), r, 2)
		grid.addWidget(self.spin_lat, r, 3)
		r +=1
		grid.addWidget(QLabel("Lon:"), r, 0)
		grid.addWidget(self.spin_lon, r, 1)
		grid.addWidget(QLabel("Max dist:"), r, 2)
		grid.addWidget(self.spin_maxdist, r, 3)
		
		# Amenities list
		r +=1
		grid.addWidget(QLabel("Amenities (select all required):"), r, 0, 1, 4)
		r +=1
		self.ed_am_filter=QLineEdit()
		self.ed_am_filter.setPlaceholderText("Filter amenities...")
		grid.addWidget(self.ed_am_filter, r, 0, 1, 3)
		self.btn_am_add=QPushButton("Add manual")
		grid.addWidget(self.btn_am_add, r, 3)
		r +=1
		self.ed_am_add=QLineEdit()
		self.ed_am_add.setPlaceholderText("Manual amenity name...")
		grid.addWidget(self.ed_am_add, r, 0, 1, 4)
		r +=1
		self.list_amenities=QListWidget()
		self.list_amenities.setSelectionMode(QListWidget.MultiSelection)
		grid.addWidget(self.list_amenities, r, 0, 1, 4)
		
		# sort
		r +=1
		grid.addWidget(QLabel("Sorting:"), r, 0)
		self.cb_sort=QComboBox()
		self.cb_sort.addItem("pricing", "pricing")
		self.cb_sort.addItem("date of availability", "date_of_availability")
		self.cb_sort.addItem("distance", "distance")
		self.cb_sort.addItem("average score", "average_score")
		grid.addWidget(self.cb_sort, r, 1, 1, 3)
		
		# buttons
		r +=1
		btns=QHBoxLayout()
		self.btn_search=QPushButton("Search")
		self.btn_export=QPushButton("Export SQL")
		self.btn_clear=QPushButton("Clear")
		btns.addWidget(self.btn_search)
		btns.addWidget(self.btn_export)
		btns.addWidget(self.btn_clear)
		btns.addStretch(1)
		grid.addLayout(btns, r, 0, 1, 4)
		
		# presets & history
		r +=1
		grid.addWidget(QLabel('Preset:'), r, 0)
		self.ed_preset=QLineEdit()
		self.ed_preset.setPlaceholderText('Preset name')
		grid.addWidget(self.ed_preset, r, 1)
		self.btn_save_preset=QPushButton('Save')
		grid.addWidget(self.btn_save_preset, r, 2)
		self.btn_history=QPushButton('History')
		grid.addWidget(self.btn_history, r, 3)
		r +=1
		grid.addWidget(QLabel('Load preset:'), r, 0)
		self.cb_presets=QComboBox()
		grid.addWidget(self.cb_presets, r, 1, 1, 2)
		self.btn_load_preset=QPushButton('Load')
		grid.addWidget(self.btn_load_preset, r, 3)
		
		left_layout.addWidget(box)
		
		# results table
		self.table=QTableWidget(0, 0)
		self.table.setSelectionBehavior(QTableWidget.SelectRows)
		self.table.setEditTriggers(QTableWidget.NoEditTriggers)
		self.table.itemSelectionChanged.connect(self.on_row_clicked)
		left_layout.addWidget(self.table, 1)
		
		scroll_left.setWidget(left)

		# map
		right=QWidget()
		right_layout=QVBoxLayout(right)
		self.map=QWebEngineView()
		right_layout.addWidget(self.map, 1)
		self.map.setHtml(make_map_html([]))
		
		split.addWidget(scroll_left)
		split.addWidget(right)
		split.setStretchFactor(0, 3)
		split.setStretchFactor(1, 2)
		root.addWidget(split)
		
		self._amenities_full=list(self.all_amenities)
		self.reload_amenities_list(self._amenities_full)
		self.btn_search.clicked.connect(self.search_clicked)
		self.btn_export.clicked.connect(self.export_clicked)
		self.btn_clear.clicked.connect(self.clear_clicked)
		self.ed_am_filter.textChanged.connect(self.on_filter_amenities)
		self.btn_am_add.clicked.connect(self.add_amenity_manual)
		self.btn_save_preset.clicked.connect(self.save_preset_clicked)
		self.btn_load_preset.clicked.connect(self.load_preset_clicked)
		self.btn_history.clicked.connect(self.history_clicked)
		self.refresh_presets()

	def reload_amenities_list(self, items):
		self.list_amenities.clear()
		for a in items:
			item=QListWidgetItem(a)
			item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
			item.setCheckState(Qt.Unchecked)
			self.list_amenities.addItem(item)

	def on_filter_amenities(self):
		query=self.ed_am_filter.text().strip().lower()
		for i in range(self.list_amenities.count()):
			item=self.list_amenities.item(i)
			text=item.text().lower()
			is_checked=item.checkState()==Qt.Checked
			if query in text or is_checked:
				item.setHidden(False)
			else:
				item.setHidden(True)

	def add_amenity_manual(self):
		txt=self.ed_am_add.text().strip()
		if not txt:
			return
		all_items=[self.list_amenities.item(i).text() for i in range(self.list_amenities.count())]
		if txt not in all_items:
			self.list_amenities.addItem(QListWidgetItem(txt))
		self.ed_am_add.setText("")
		for i in range(self.list_amenities.count()):
			if self.list_amenities.item(i).text()==txt:
				self.list_amenities.item(i).setCheckState(Qt.Checked)
				break

	def clear_clicked(self):
		self.cb_where.setCurrentIndex(0)
		self.spin_bedrooms.setValue(0)
		self.spin_baths.setValue(0.0)
		self.spin_min_price.setValue(0.0)
		self.spin_max_price.setValue(0.0)
		self.chk_wheel.setChecked(False)
		self.chk_dist.setChecked(False)
		self.spin_lat.setValue(0.0)
		self.spin_lon.setValue(0.0)
		self.spin_maxdist.setValue(0.0)
		self.ed_am_filter.setText("")
		self.ed_am_add.setText("")
		for i in range(self.list_amenities.count()):
			item = self.list_amenities.item(i)
			item.setCheckState(Qt.Unchecked)
			item.setHidden(False)

	def refresh_presets(self):
		try:
			rows=list_presets(self.user['user_id'])
		except Exception:
			rows=[]
		self.cb_presets.clear()
		for r in rows:
			self.cb_presets.addItem(r['preset_name'], r['filter_data'])

	def save_preset_clicked(self):
		name=self.ed_preset.text().strip()
		if not name:
			QMessageBox.warning(self, 'Preset', 'Enter preset name')
			return
		filters=self.collect_filters()
		try:
			save_preset(self.user['user_id'], name, filters)
			self.refresh_presets()
			QMessageBox.information(self, 'Preset', 'Saved')
		except Exception as e:
			QMessageBox.critical(self, 'Preset', str(e))

	def load_preset_clicked(self):
		j=self.cb_presets.currentData()
		if not j:
			return
		try:
			filters=json.loads(j)
		except Exception:
			QMessageBox.warning(self, 'Preset', 'Invalid preset data')
			return
		if 'where_text' in filters:
			self.cb_where.setCurrentText(filters.get('where_text') or '')
		if 'start_date' in filters:
			self.date_start.setDate(QDate.fromString(filters['start_date'], 'yyyy-MM-dd'))
		if 'end_date' in filters:
			self.date_end.setDate(QDate.fromString(filters['end_date'], 'yyyy-MM-dd'))
		if 'adults' in filters:
			self.spin_adults.setValue(int(filters.get('adults', 0)))
		if 'children' in filters:
			self.spin_children.setValue(int(filters.get('children', 0)))
		if 'min_bedrooms' in filters:
			self.spin_bedrooms.setValue(int(filters.get('min_bedrooms', 0)))
		if 'min_baths' in filters:
			self.spin_baths.setValue(float(filters.get('min_baths', 0)))
		if 'min_price' in filters:
			self.spin_min_price.setValue(float(filters.get('min_price', 0)))
		if 'max_price' in filters:
			self.spin_max_price.setValue(float(filters.get('max_price', 0)))
		if 'wheelchair' in filters:
			self.chk_wheel.setChecked(bool(filters.get('wheelchair', False)))
		if 'use_distance' in filters:
			self.chk_dist.setChecked(bool(filters.get('use_distance', False)))
		if 'center_lat' in filters:
			self.spin_lat.setValue(float(filters.get('center_lat', 0)))
		if 'center_lon' in filters:
			self.spin_lon.setValue(float(filters.get('center_lon', 0)))
		if 'maxdist' in filters:
			self.spin_maxdist.setValue(float(filters.get('maxdist', 0)))
		
		amen=set(filters.get('amenities_all') or [])
		for i in range(self.list_amenities.count()):
			it=self.list_amenities.item(i)
			if it.text() in amen:
				it.setCheckState(Qt.Checked)
			else:
				it.setCheckState(Qt.Unchecked)
			
		sort_val=filters.get('sort_by')
		if sort_val is not None:
			idx=self.cb_sort.findData(sort_val)
			if idx>=0:
				self.cb_sort.setCurrentIndex(idx)
		QMessageBox.information(self, 'Preset', 'Loaded into filters')

	def history_clicked(self):
		try:
			rows=list_history(self.user['user_id'], 20)
		except Exception as e:
			QMessageBox.critical(self, 'History', str(e))
			return
		if not rows:
			QMessageBox.information(self, 'History', 'No history yet')
			return
		out=[]
		for r in rows:
			note_preview=r['note'][:50] + "..." if r['note'] else ""
			out.append(f"{r['executed_at']} (id={r['history_id']}): {note_preview}")
		QMessageBox.information(self, 'History (latest 20)', "\n".join(out))

	def collect_filters(self):
		use_dates=self.chk_dates.isChecked()
		start_qdate=self.date_start.date()
		end_qdate=self.date_end.date()
		nights=1
		if use_dates:
			dif=start_qdate.daysTo(end_qdate)
			if dif>0:
				nights=dif
			else:
				nights=1
		
		checked_amenities=[]
		for i in range(self.list_amenities.count()):
			item=self.list_amenities.item(i)
			if item.checkState()==Qt.Checked:
				checked_amenities.append(item.text())
				
		return {
			"where_text": self.cb_where.currentText().strip(),
			"start_date": start_qdate.toString("yyyy-MM-dd"),
			"end_date": end_qdate.toString("yyyy-MM-dd"),
			"use_dates": use_dates,
			"nights": nights,
			"adults": int(self.spin_adults.value()),
			"children": int(self.spin_children.value()),
			"min_bedrooms": int(self.spin_bedrooms.value()),
			"min_baths": float(self.spin_baths.value()),
			"min_price": float(self.spin_min_price.value()),
			"max_price": float(self.spin_max_price.value()),
			"wheelchair": self.chk_wheel.isChecked(),
			"use_distance": self.chk_dist.isChecked(),
			"center_lat": float(self.spin_lat.value()),
			"center_lon": float(self.spin_lon.value()),
			"maxdist": float(self.spin_maxdist.value()),
			"amenities_all": checked_amenities,
			"sort_by": self.cb_sort.currentData(),
		}

	def search_clicked(self):
		if PRINT_REQUESTS:
			print(f"-- SQL for {inspect.currentframe().f_code.co_name} --")

		filters=self.collect_filters()
		sql, params, headers=build_sql(filters)
		try:
			rows=run_query(sql, params)
		except Exception as e:
			QMessageBox.critical(self, "SQL error", str(e))
			return
		# save history
		try:
			save_history(self.user['user_id'], sql, params, filters)
		except Exception:
			pass
		# save for export
		self.last_sql=sql
		self.last_params=params
		self.headers=headers
		self.fill_table(rows, headers)
		self.map.setHtml(make_map_html(rows))

	def fill_table(self, rows, headers):
		self.table.clear()
		self.table.setRowCount(0)
		self.table.setColumnCount(len(headers))
		self.table.setHorizontalHeaderLabels(headers)
		for r, row in enumerate(rows):
			self.table.insertRow(r)
			for c, h in enumerate(headers):
				v=row.get(h)
				txt="" if v is None else str(v)
				it=QTableWidgetItem(txt)
				if h in ("nightly_price", "total_price", "review_scores_rating", "dist"):
					it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
				self.table.setItem(r, c, it)
		self.table.resizeColumnsToContents()

	def on_row_clicked(self):
		if not self.headers:
			return
		row=self.table.currentRow()
		if row < 0:
			return

		def get(col):
			if col not in self.headers:
				return ""
			idx=self.headers.index(col)
			it=self.table.item(row, idx)
			return it.text() if it else ""

		lat=get("latitude")
		lon=get("longitude")
		listing_url=get("listing_url")
		msg=(
			f" {get('name')}\n"
			f"- listing_url: {get('listing_url')}\n"
			f"- property_id: {get('property_id')}\n"
			f"- type: {get('property_type')} / {get('room_type')}\n"
			f"- accommodates: {get('accommodates')}\n"
			f"- bedrooms: {get('bedrooms')} | beds: {get('beds')}\n"
			f"- bathrooms_text: {get('bathrooms_text')}\n"
			f"- nightly_price: {get('nightly_price')}\n"
			f"- total_price: {get('total_price')}\n"
			f"- rating: {get('review_scores_rating')}\n"
			f"- first_available_date: {get('first_available_date')}\n"
			f"- lat/lon: {lat}, {lon}\n"
		)
		if "dist" in self.headers:
			msg +=f"- dist: {get('dist')}\n"
			
		box=QMessageBox(self)
		box.setWindowTitle("Detail")
		box.setText(msg)
		
		btn_airbnb=None
		if listing_url:
			btn_airbnb=box.addButton("Open Airbnb", QMessageBox.ActionRole)
			
		btn_map=None
		if lat and lon:
			btn_map=box.addButton("Open Google Maps", QMessageBox.ActionRole)
			
		box.addButton(QMessageBox.Ok)
		box.exec_()
		
		if box.clickedButton()==btn_map and lat and lon:
			webbrowser.open(f"https://www.google.com/maps?q={lat},{lon}")
		if box.clickedButton()==btn_airbnb:
			webbrowser.open(listing_url)

	def export_clicked(self):
		if not self.last_sql:
			QMessageBox.warning(self, "Export", "No query yet. Click Search first.")
			return
		default_name=f"viewbnb_query_{datetime.now().strftime('%Y%m%d_%H%M%S')}.sql"
		path, _=QFileDialog.getSaveFileName(self, "Save SQL", default_name, "SQL Files (*.sql)")
		if not path:
			return
		base=os.path.splitext(path)[0]
		sql_path=base + ".sql"
		params_path=base + ".params.json"
		with open(sql_path, "w", encoding="utf-8") as f:
			f.write("-- ViewBnB exported query\n")
			f.write("-- Params for %s placeholders are stored in .params.json\n\n")
			f.write(self.last_sql.strip() + "\n")
		with open(params_path, "w", encoding="utf-8") as f:
			json.dump(self.last_params, f, ensure_ascii=False, indent=2)
		QMessageBox.information(self, "Exported", f"Saved:\n- {sql_path}\n- {params_path}")

def list_where_suggestions(limit=200):
	if PRINT_REQUESTS:
		print(f"-- SQL for {inspect.currentframe().f_code.co_name} --")
	
	rows=run_query(
		"SELECT DISTINCT neighbourhood_cleansed AS s FROM neighbourhood WHERE neighbourhood_cleansed IS NOT NULL ORDER BY 1 LIMIT %s",
		[limit]
	)
	return [r["s"] for r in rows if r.get("s")]

def list_amenities(limit=500):
	if PRINT_REQUESTS:
		print(f"-- SQL for {inspect.currentframe().f_code.co_name} --")
	
	rows=run_query(
		"SELECT amenity_name, COUNT(*) AS cnt FROM amenity GROUP BY amenity_name ORDER BY cnt DESC, amenity_name ASC LIMIT %s",
		[limit]
	)
	return [r["amenity_name"] for r in rows if r.get("amenity_name")]

class MainWindow(QWidget):
	def __init__(self, user: dict, where_suggestions, all_amenities):
		super().__init__()
		self.user=user
		self.where_suggestions=where_suggestions
		self.all_amenities=all_amenities
		try:
			log_event('OPEN', int(user['user_id']), True)
		except Exception as e:
			print(f"Logging error: {e}")

		self.setWindowTitle("ViewBnB")
		self.resize(1350, 820)
		root=QVBoxLayout(self)
		top=QHBoxLayout()
		self.lb_user=QLabel(f"Logged in as: {user['user_name']} (id={user['user_id']})")
		top.addWidget(self.lb_user)
		self.btn_new=QPushButton("New Tab")
		self.btn_rename=QPushButton("Rename Tab")
		self.btn_close=QPushButton("Close Tab")
		top.addWidget(self.btn_new)
		top.addWidget(self.btn_rename)
		top.addWidget(self.btn_close)
		root.addLayout(top)
		self.tabs=QTabWidget()
		root.addWidget(self.tabs, 1)
		self.btn_new.clicked.connect(self.new_tab)
		self.btn_rename.clicked.connect(self.rename_tab)
		self.btn_close.clicked.connect(self.close_tab)
		self.new_tab()

	def new_tab(self):
		tab=SearchTab(self.user, self.where_suggestions, self.all_amenities)
		idx=self.tabs.addTab(tab, f"Search {self.tabs.count()+1}")
		self.tabs.setCurrentIndex(idx)

	def rename_tab(self):
		idx=self.tabs.currentIndex()
		if idx < 0:
			return
		old=self.tabs.tabText(idx)
		name, ok=QInputDialog.getText(self, "Rename tab", "Tab name:", text=old)
		if ok and name.strip():
			self.tabs.setTabText(idx, name.strip())

	def close_tab(self):
		idx=self.tabs.currentIndex()
		if idx < 0:
			return
		self.tabs.removeTab(idx)

def main():
	# Define and parse command-line argument
	parser = argparse.ArgumentParser(description="viewbnb app interface")

	parser.add_argument(
		"-v", "--print-requests", action="store_true", 
		help="Print all sql requests to stdout."
	)
	
	args = parser.parse_args()
	global PRINT_REQUESTS 
	PRINT_REQUESTS= args.print_requests
	app=QApplication([])

	# login
	login=LoginWindow()
	login.show()
	app.exec_()
	if not login.user:
		return

	# preload suggestions
	try:
		where_sug=list_where_suggestions(600)
		amenities=list_amenities(1200)
	except Exception as e:
		QMessageBox.critical(None, "DB error", str(e))
		return
	w=MainWindow(login.user, where_sug, amenities)
	w.show()
	app.exec_()

if __name__=="__main__":
	main()
