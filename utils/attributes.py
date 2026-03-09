import json
import re
import hashlib
from typing import Union
from pathlib import Path
import colorama
import traceback
import sys

colorama.init(autoreset=True)

LISTING_ATTRIBUTE_RENAMING = {
	"id":"property_id",
	"amenities": "amenity_name",
	"name":"property_name"
}

CALENDAR_ATTRIBUTE_RENAMING = {
	"listing_id": "property_id"
}

REVIEW_ATTRIBUTE_RENAMING = {
	"listing_id": "property_id",
	"id": "review_id",
	"reviewer_id": "user_id",
	"reviewer_name": "user_name",
	"date":"review_date"
}

LISTING_ATTRIBUTE_TYPES = {
	# identifiers
	"id": "int",
	"listing_url": "str",
	"scrape_id": "int",
	"host_id": "int",
	"host_url": "str",

	# date and time
	"last_scraped": "datetime",
	"calendar_last_scraped": "datetime",
	"calendar_updated": "datetime",
	"host_since": "date",
	"first_review": "datetime",
	"last_review": "datetime",

	# strings
	"source": "str",
	"name": "str",
	"description": "str",
	"neighborhood_overview": "str",
	"picture_url": "str",
	"host_name": "str",
	"host_location": "str",
	"host_about": "str",
	"host_response_time": "str",
	"host_thumbnail_url": "str",
	"host_picture_url": "str",
	"host_neighbourhood": "str",
	"neighbourhood": "str",
	"neighbourhood_cleansed": "str",
	"neighbourhood_group_cleansed": "str",
	"property_type": "str",
	"room_type": "str",
	"bathrooms_text": "str",
	"license": "str",

	# booleans
	"host_is_superhost": "bool",
	"host_has_profile_pic": "bool",
	"host_identity_verified": "bool",
	"has_availability": "bool",
	"instant_bookable": "bool",

	# numerics
	"host_response_rate": "float", 
	"host_acceptance_rate": "float",
	"host_listings_count": "int",
	"host_total_listings_count": "int",
	"latitude": "float",
	"longitude": "float",
	"accommodates": "int",
	"bathrooms": "float",
	"bedrooms": "int",
	"beds": "int",
	"price": "float",
	"minimum_nights": "int",
	"maximum_nights": "int",
	"minimum_minimum_nights": "int",
	"maximum_minimum_nights": "int",
	"minimum_maximum_nights": "int",
	"maximum_maximum_nights": "int",
	"minimum_nights_avg_ntm": "float",
	"maximum_nights_avg_ntm": "float",
	"availability_30": "int",
	"availability_60": "int",
	"availability_90": "int",
	"availability_365": "int",
	"number_of_reviews": "int",
	"number_of_reviews_ltm": "int",
	"number_of_reviews_l30d": "int",
	"availability_eoy": "int",
	"number_of_reviews_ly": "int",
	"estimated_occupancy_l365d": "float",
	"estimated_revenue_l365d": "float",
	
	# Review Scores 
	"review_scores_rating": "float",
	"review_scores_accuracy": "float",
	"review_scores_cleanliness": "float",
	"review_scores_checkin": "float",
	"review_scores_communication": "float",
	"review_scores_location": "float",
	"review_scores_value": "float",
	
	# Calculated Host Listings
	"calculated_host_listings_count": "int",
	"calculated_host_listings_count_entire_homes": "int",
	"calculated_host_listings_count_private_rooms": "int",
	"calculated_host_listings_count_shared_rooms": "int",
	"reviews_per_month": "float",

	# others
	"host_verifications": "list[str]", 
	"amenities": "list[str]"
}

CALENDAR_ATTRIBUTE_TYPES = {
	# identifiers
	"listing_id": "int",

	# date and time
	"date": "date", 

	# booleans
	"available": "bool",

	# numerics
	"price": "float",
	"adjusted_price": "float",
	"minimum_nights": "int",
	"maximum_nights": "int"
}

REVIEW_ATTRIBUTE_TYPES = {
	# identifiers
	"listing_id": "int",
	"id": "int",
	"reviewer_id": "int",

	# date and time
	"date": "date",

	# string
	"reviewer_name": "str",
	"comments": "str"
}

MAP_INDEX_TO_TABLE = {
	0 :"listings",
	1 :"calendar",
	2 :"reviews"
}

MAP_TABLE_TO_INDEX = {
	"listings":0,
	"calendar":1,
	"reviews":2
}

ATTRIBUTE_TYPES = [LISTING_ATTRIBUTE_TYPES, CALENDAR_ATTRIBUTE_TYPES, REVIEW_ATTRIBUTE_TYPES]

ATTRIBUTE_RENAMING = [LISTING_ATTRIBUTE_RENAMING, CALENDAR_ATTRIBUTE_RENAMING, REVIEW_ATTRIBUTE_RENAMING]

NEW_ATTRIBUTES_CONTRUCTS = {
	"neighbourhood_id":["neighbourhood", "neighbourhood_cleansed", "neighbourhood_group_cleansed"]
}

NEW_ATTRIBUTES_TYPES = {
	"neighbourhood_id":"int"
}

MAP_TABLE_NAME_TO_CSV = {
	'property':'listings',
	'stay':'listings',
	'availability':'listings',
	'review_score':'listings',
	'estimation':'listings',
	'host':'listings',
	'neighbourhood':'listings',
	'amenity':'listings',
	'calendar':'calendar',
	'review':'reviews',
	'app_user':'reviews'
}

LAST_SAVED_TABLE_COLUMNS = {
	"neighbourhood": [
		"neighbourhood_id",
		"neighbourhood",
		"neighbourhood_cleansed",
		"neighbourhood_group_cleansed"
	],
	"host": [
		"host_id",
		"host_url",
		"host_name",
		"host_since",
		"host_location",
		"host_about",
		"host_response_time",
		"host_response_rate",
		"host_acceptance_rate",
		"host_is_superhost",
		"host_thumbnail_url",
		"host_picture_url",
		"host_neighbourhood",
		"host_listings_count",
		"host_total_listings_count",
		"host_verifications",
		"host_has_profile_pic",
		"host_identity_verified"
	],
	"property": [
		"property_id",
		"listing_url",
		"scrape_id",
		"last_scraped",
		"source",
		"host_id",
		"neighbourhood_id",
		"name",
		"description",
		"neighborhood_overview",
		"picture_url",
		"latitude",
		"longitude",
		"price",
		"property_type",
		"room_type",
		"accommodates",
		"bathrooms_text",
		"bedrooms",
		"beds"
	],
	"amenity": [
		"property_id",
		"amenity_name"
	],
	"app_user": [
		"user_id",
		"user_name"
	],
	"availability": [
		"property_id",
		"has_availability",
		"availability_30",
		"availability_60",
		"availability_90",
		"availability_365"
	],
	"calendar": [
		"property_id",
		"date",
		"available",
		"price",
		"adjusted_price",
		"minimum_nights",
		"maximum_nights"
	],
	"estimation": [
		"property_id",
		"estimated_occupancy_l365d",
		"estimated_revenue_l365d"
	],
	"review": [
		"review_id",
		"property_id",
		"review_date",
		"user_id",
		"comments"
	],
	"review_score": [
		"property_id",
		"number_of_reviews",
		"review_scores_rating",
		"review_scores_accuracy",
		"review_scores_cleanliness",
		"review_scores_checkin",
		"review_scores_communication",
		"review_scores_location"
	],
	"stay": [
		"property_id",
		"minimum_nights",
		"maximum_nights"
	],
	"accounts": [
		"account_id",
		"username",
		"password",
		"created_at"
	],
	"loginevent": [
		"event_id",
		"account_id",
		"event_type",
		"event_at",
		"is_success"
	],
	"queryhistory": [
		"history_id",
		"account_id",
		"executed_at",
		"content_sql",
		"note"
	],
	"searchpreset": [
		"preset_id",
		"account_id",
		"preset_name",
		"filter_data"
	]
}

INSERTION_PRIORITY_ORDER = ["neighbourhood", "host", "property", "app_user", "stay", "availability", "review_score", "estimation", "amenity", "review", "calendar"]

TABLE_COLUMNS = {}

def rename_attributes(
	original_names:list[str],
	table_csv_name:str,
	reverse:bool=False
) -> list[str]:
	"""
	Renames a list of attributes from the naming used the csv files 
	to the naming used in the database (and reverse).
	"""
	index=MAP_TABLE_TO_INDEX.get(table_csv_name)
	if index==None:
		raise ValueError(
			"argument table_csv_name={} is not recognised".format(table_csv_name)
		)
	if(reverse):
		mapping = {}
		for old_name, new_name in ATTRIBUTE_RENAMING[index].items():
			mapping[new_name] = old_name
	else:
		mapping=ATTRIBUTE_RENAMING[index]
	
	res = []
	for old_name in original_names:
		res.append(mapping.get(old_name, old_name))
	
	return res

def expand_attributes(
	original_names:list[str],
	table_csv_name:str
)-> list[str]:
	index=MAP_TABLE_TO_INDEX.get(table_csv_name)
	if index==None:
		raise ValueError(
			"argument table_csv_name={} is not recognised".format(table_csv_name)
		)
		
	res = []
	for name in original_names:
		if NEW_ATTRIBUTES_CONTRUCTS.get(name):
			res += expand_attributes(
				NEW_ATTRIBUTES_CONTRUCTS.get(name), table_csv_name
			)
		res.append(name)
	return list(set(res))

def parse_schema_to_dict(filename: str):
	current_table = None
	columns = []

	# grep "^[^ABD-Z]" filters out lines starting with A, B, or D-Z
	valid_line_pattern = re.compile(r'^[^ABD-Z]')
	

	with open(filename, 'r') as f:
		for line in f:
			# grep "^[^ABD-Z]"
			if not valid_line_pattern.match(line):
				continue
			
			line = line.strip()
			if not line:
				continue

			# s/CREATE TABLE \([a-z0-9_]\+\)/"\1"/
			create_match= re.search(r'CREATE TABLE ([a-z0-9_]+)', line, re.IGNORECASE)
			if create_match:
				current_table = create_match.group(1).lower()
				columns = []
				continue

			# s/);/"\]/
			if ');' in line:
				if current_table:
					TABLE_COLUMNS[current_table] = columns
				current_table= None
				continue

			# s/^\([a-z0-9_]\+\).*/"\1"/
			col_match= re.match(r'^([a-z0-9_]+)', line)
			if col_match and current_table:
				col_name = col_match.group(1).lower()
				if col_name.lower() not in ['primary', 'constraint', 'foreign', 'index', 'unique']:
					columns.append(col_name)
	
	return TABLE_COLUMNS

def get_attributes(
	table_name:str,
	sql_file_path:Union[str, Path]
) -> list[str]:
	"""
	Parses a SQL file to extract the column names (attributes) defined 
	in the CREATE TABLE statement for a specified table.
	"""
	if TABLE_COLUMNS.get(table_name):
		return TABLE_COLUMNS.get(table_name)

	if not Path(sql_file_path).exists():
		return LAST_SAVED_TABLE_COLUMNS.get(table_name)

	parse_schema_to_dict(sql_file_path)
	if not TABLE_COLUMNS.get(table_name):
		raise ValueError(
			"argument table_name={} is not recognised".format(table_name)
		)
	return TABLE_COLUMNS.get(table_name)

def hash_primary_key(attributes:list[str]) -> int:
	canonical_bytes = b'\n'.join(s.encode('utf-8') for s in attributes)
	hex_digest = hashlib.sha256(canonical_bytes).hexdigest()
	return int(hex_digest, 16)


def get_type(
	table_csv_name:str,
	attribute_name:str
) -> str:
	"""
	Get the type of the attribute attribute_name in the table table_csv_name
	"""
	index=MAP_TABLE_TO_INDEX.get(table_csv_name)
	if index==None:
		raise ValueError(
			"argument table_csv_name={} is not recognised".format(table_csv_name)
		)

	res= ATTRIBUTE_TYPES[index].get(attribute_name)
	if not res :
		res = NEW_ATTRIBUTES_TYPES.get(attribute_name)
	if not res :
		raise ValueError(
			"attribute_name={} of table_csv_name={} could not be found".format(attribute_name, table_csv_name)
		)
	return res


def _sql_quote(s: str) -> str:
	return "'" + s.replace("'", "''") + "'"


def _is_nullish(v) -> bool:
	if v is None:
		return True
	if isinstance(v, str):
		t = v.strip()
		return t == "" or t.upper() in {"N/A", "NA", "NULL", "NONE", "NAN"}
	return False

def get_insert(
	table_csv_name:str,
	attribute_name:str,
	value:str
) -> Union[str, list[str]]:
	"""
	Processes a raw string value according to its expected data type 
	derived from the table and attribute name and formats it as a 
	SQL string literal or numeric value.
	"""
	index=MAP_TABLE_TO_INDEX.get(table_csv_name)
	if index==None:
		raise ValueError(
			"argument table_csv_name={} is not recognised".format(table_csv_name)
		)
	
	attribute_type = ATTRIBUTE_TYPES[index].get(attribute_name)
	
	if _is_nullish(value):
		return ["NULL"] if attribute_type == "list[str]" else "NULL"

	try:
		if attribute_type == "float":
			v = str(value).strip().replace(",", "").strip("$").strip("%")
			return "NULL" if _is_nullish(v) else str(float(v))
		if attribute_type == "int":
			v = str(value).strip().replace(",", "")
			return "NULL" if _is_nullish(v) else str(int(v))
		
		if attribute_type=="list[str]":
			if attribute_name=="host_verifications":
				value = re.sub(r"\[ *(.*) *\]",r'"\1"', value)
				value = re.sub(r", *'([\w \d]+)'",r',"\1"', value)
			
			if not value or value==None or value=="None" or value.strip()=="":
				return ['NULL']
			
			if attribute_name=="host_verifications":
				return ["'{}'".format(value.replace('"', "").replace("'", ""))]
			
			liste = json.loads(value)
			n=len(liste)
			
			items = [
				"{}".format(liste[i].strip('"').strip("'").replace("'", "''"))
				for i in range(0, n)
			]
			return [_sql_quote(str(item)) for item in items]
		
		if attribute_type == "bool":
			v = str(value).strip().lower()
			if v in {"f", "false", "n", "no", "0"}:
				return "FALSE"
			if v in {"t", "true", "y", "yes", "1"}:
				return "TRUE"
			return "NULL"
		
		return _sql_quote(str(value))

	except ValueError as e:
		print("[{}get_insert ERROR{}] (attribute_name={}, attribute_type={}, value={})".format(colorama.Fore.RED, colorama.Style.RESET_ALL, attribute_name, attribute_type, value), e, file=sys.stderr)
		traceback.print_exc(file=sys.stderr)
		raise

