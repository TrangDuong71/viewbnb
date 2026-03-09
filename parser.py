import sys
import colorama
import utils.attributes
from typing import Union
from pathlib import Path
import csv
import utils.csv_files
import argparse
from pathlib import Path
import math
from itertools import islice
import multiprocessing
import logging

# ==========================
# Configuration & Globals
# ==========================
colorama.init(autoreset=True)
logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")
NUM_WORKERS = multiprocessing.cpu_count()
SCHEMA_FILE = Path("./schema-viewbnb-db.sql")
utils.attributes.parse_schema_to_dict(SCHEMA_FILE)
VALID_TABLES = set(utils.attributes.MAP_TABLE_NAME_TO_CSV.keys())

def print_list_with_alter_coloring(
	values,
	attribute_names,
	attribute_of_interest
):
	colors = [colorama.Fore.MAGENTA, colorama.Fore.BLUE, colorama.Fore.GREEN, colorama.Fore.YELLOW, colorama.Fore.CYAN]
	print(" [", end='')
	for i in range(len(values)):
		s = values[i]
		try:
			index = attribute_of_interest.index(attribute_names[i])
			s = '{}{}{}:{}'.format( colors[index%len(colors)], attribute_of_interest[index],colorama.Style.RESET_ALL, s)
		except ValueError:
			correction = 1
		print(s, file=sys.stderr, end='')
		if i!=len(values)-1:
			print(', ', file=sys.stderr, end='')
	print("]")


def parse(
	table_csv_path: Union[str, Path],
	table_csv_name: str,
	table_name: str,
	entry_separator: str = ";",
	verbose: bool = False,
	bug_fixing: bool = False,
	multi_threading:bool=False,
	start_line=-1,
	num_lines=-1
) -> list[str]:
	"""
	Parse a CSV file and generate SQL INSERT statements.

	The function reads a CSV file corresponding to a database table,
	normalizes its data according to the SQL schema, and prints
	INSERT statements while avoiding duplicates.

	Args:
		table_csv_path (Union[str, Path]): Path to the CSV file.
		table_csv_name (str): CSV logical name (used for mapping attributes).
		table_name (str): Target SQL table name.
		entry_separator (str): CSV column delimiter.
		verbose (bool): Enable verbose output.
		bug_fixing (bool): Interactive mode for debugging line by line.

	Returns:
		list[str]: Generated SQL INSERT statements.
	"""
	
	# Every table requires a specific csv
	if not utils.attributes.MAP_TABLE_NAME_TO_CSV.get(table_name) or utils.attributes.MAP_TABLE_NAME_TO_CSV.get(table_name) != table_csv_name:
		return []
	
	# Normalize path
	if isinstance(table_csv_path, str):
		table_csv_path = Path(table_csv_path)

	if verbose or bug_fixing:
		print("[{}table_csv_name{}] {}".format(colorama.Fore.MAGENTA, colorama.Style.RESET_ALL, table_csv_name), file=sys.stderr)
		print("[{}table_name{}] {}".format(colorama.Fore.MAGENTA, colorama.Style.RESET_ALL, table_name), file=sys.stderr)
		print("[{}SCHEMA_FILE{}] {}".format(colorama.Fore.MAGENTA, colorama.Style.RESET_ALL, SCHEMA_FILE), file=sys.stderr)
	
	# Retrieve attributes from schema and CSV mapping
	table_attributes_names_db = utils.attributes.get_attributes(
		table_name, SCHEMA_FILE
	)
	if verbose or bug_fixing:
		print("[{}table_attributes_names_db{}] n ={}".format(colorama.Fore.MAGENTA, colorama.Style.RESET_ALL, len(table_attributes_names_db)), table_attributes_names_db, file=sys.stderr)
	
	table_attributes_names_orig = utils.attributes.rename_attributes(
		table_attributes_names_db, table_csv_name, reverse=True
	)
	if bug_fixing:
		print("[{}table_attributes_names_orig{}] n ={}".format(colorama.Fore.MAGENTA, colorama.Style.RESET_ALL, len(table_attributes_names_orig)), table_attributes_names_orig, file=sys.stderr)
	
	table_attributes_of_interest_orig = utils.attributes.expand_attributes(
		table_attributes_names_orig, table_csv_name
	)
	if bug_fixing:
		print("[{}table_attributes_of_interest_orig{}] n ={}".format(colorama.Fore.MAGENTA, colorama.Style.RESET_ALL, len(table_attributes_of_interest_orig)), file=sys.stderr, end='')
		print_list_with_alter_coloring(table_attributes_of_interest_orig, table_attributes_of_interest_orig, table_attributes_of_interest_orig)
	
	sql_insert_statements = []
	# open a file for read-only purposes
	f = open(table_csv_path, 'r', encoding="utf-8")
	
	# Create a CSV reader object
	reader_csv = csv.reader(f, delimiter=entry_separator)

	# get the attributes and their order
	attribute_names =[attr.rstrip("\n") for attr in next(reader_csv)]

	if bug_fixing:
		print("[{}attribute_names{}] n ={}".format(colorama.Fore.MAGENTA, colorama.Style.RESET_ALL, len(attribute_names)), attribute_names, file=sys.stderr)
	
	renamed_attributes = utils.attributes.rename_attributes(
		attribute_names, table_csv_name
	)
	
	if multi_threading:
		rows_to_skip = start_line - 1 
		# go to the start index, and stop after num_lines
		data_iterator = islice(reader_csv, rows_to_skip, rows_to_skip + num_lines)
	else :
		data_iterator = reader_csv
	
	# Loop over each stripped line of the input file f
	total_lines_read = 1
	for items in data_iterator:
		
		if bug_fixing:
			print("[{}renamed_attributes{}] n ={}".format(colorama.Fore.YELLOW, colorama.Style.RESET_ALL, len(renamed_attributes)), file=sys.stderr, end='')
			print_list_with_alter_coloring(renamed_attributes, attribute_names, table_attributes_of_interest_orig)
			print("[{}items{}] n ={} l ={}".format(colorama.Fore.YELLOW, colorama.Style.RESET_ALL, len(items), total_lines_read+1), file=sys.stderr, end='')
			print_list_with_alter_coloring(items, attribute_names, table_attributes_of_interest_orig)
		
		num_attributes = len(items)

		if num_attributes != len(renamed_attributes):
			print("[{}ERROR{}] Skipping line {}. Expected {} columns, found {}.".format(colorama.Fore.RED, colorama.Style.RESET_ALL, total_lines_read + 1, len(renamed_attributes), num_attributes), file=sys.stderr)
			total_lines_read += 1
			continue

		# Loop over each attribute in the array items and assigning them to the position of their correpong attribute in our attributes of interest
		i = 0
		j = 0

		# Initialize all attributes as NULL
		attribute_value = ['NULL' for v in table_attributes_of_interest_orig]

		# Fill values from CSV
		while i < num_attributes and j<len(table_attributes_of_interest_orig):
			if attribute_names[i] in table_attributes_of_interest_orig:
				index = table_attributes_of_interest_orig.index(attribute_names[i])

				attribute_value[index] = utils.attributes.get_insert(
					table_csv_name, attribute_names[i], items[i]
				)
				j+=1
			i+=1
		
		# Constructing a composite primary key by hash if instructed
		for k in range(len(table_attributes_of_interest_orig)):
			if utils.attributes.NEW_ATTRIBUTES_CONTRUCTS.get(table_attributes_of_interest_orig[k]):
				list_arg = []
				for att_name in utils.attributes.NEW_ATTRIBUTES_CONTRUCTS.get(table_attributes_of_interest_orig[k]):
					index = table_attributes_of_interest_orig.index(att_name)
					list_arg.append(attribute_value[index])
				attribute_value[k] = str(utils.attributes.hash_primary_key(list_arg))
		
		# Grouping the values for the insert statements
		insert_values = []
		for attr_name in table_attributes_names_orig:
			index = table_attributes_of_interest_orig.index(attr_name)
			if utils.attributes.get_type(table_csv_name, table_attributes_of_interest_orig[index]).startswith("list"):
				tmp_insert_values = []
				for item in attribute_value[index]:
					if insert_values:
						for insert_val in insert_values:
							tmp_insert_values.append(insert_val+ [item])
					else :
						tmp_insert_values.append([item])
					
				insert_values= tmp_insert_values
			else:
				item=attribute_value[index]				
				if insert_values:
					for i in range(len(insert_values)):
						insert_values[i] += [item]
				else :
					insert_values.append([item])
		
		# Writing the insert statements
		for values in insert_values:
			insertion_string="INSERT INTO {} VALUES ({}) ON CONFLICT DO NOTHING;".format(
				table_name, str(", ".join(values))
			)
			if bug_fixing:
				print("\r[{}OUT{}] ".format(colorama.Fore.BLUE, colorama.Style.RESET_ALL), end="", file=sys.stderr)
				print_list_with_alter_coloring(values, table_attributes_names_orig, table_attributes_of_interest_orig)
			
			sql_insert_statements.append(insertion_string)

		total_lines_read+=1
		if bug_fixing:
			awnser = input("[{}line {}{}] continue? y/n ".format(colorama.Fore.MAGENTA, total_lines_read, colorama.Style.RESET_ALL)).lower()
			if awnser.startswith('n'):
				break
	f.close()
	unique_sql_insert_statements = list(set(sql_insert_statements))
	return unique_sql_insert_statements


def worker_parser(
	table_csv_path, 
	table_name, 
	start_line, 
	num_lines, args
) -> list[str]:
	""" New worker function wrapper for parallelism """
	if args.verbose:
		print(f"Worker processing {table_name} starting at line {start_line} for {num_lines} lines...", file=sys.stderr)
	return parse(
		start_line=start_line,
		num_lines=num_lines,
		table_csv_path=table_csv_path, 
		table_csv_name=table_csv_name,
		table_name=table_name,
		entry_separator=utils.csv_files.Default_separator, 
		verbose=args.verbose, 
		bug_fixing=args.bug_fixing,
		multi_threading=args.multi_threading
	)


if __name__ == "__main__":
	# Define and parse command-line arguments
	parser = argparse.ArgumentParser(description="Airbnb CSV to SQL Parser")

	parser.add_argument(
		"csv_path", nargs='+',
		help="Path(s) to the input CSV file(s) or folder(s) containing CSV file(s)"
	)
	parser.add_argument(
		"-t", "--tables",
		choices=VALID_TABLES, nargs='*', default=VALID_TABLES,
		help=f"The target table(s) for parsing. If omitted, ALL tables are processed. Options: {', '.join(VALID_TABLES)}."
	)
	parser.add_argument(
		"-s", "--separator", default=',', 
		help="Entry separator used in the CSV. Default is ','."
	)
	parser.add_argument(
		"-v", "--verbose", action="store_true", 
		help="Enable verbose logging to stderr."
	)
	parser.add_argument(
		"-d", "--delete-old", action="store_true", 
		help="Print DELETE FROM statement before inserts."
	)
	parser.add_argument(
		"-m", "--multi-threading", action="store_true", 
		help="Paralellise every csv across all available cores."
	)
	parser.add_argument(
		"-b", "--bug-fixing", action="store_true", 
		help="Enable bug-fixing mode (pauses after each line)."
	)
	parser.add_argument(
		"-k", "--keep", action="store_true",  default=False,
		help="Keep temporary files"
	)
	
	args = parser.parse_args()

	for  table_name in utils.attributes.INSERTION_PRIORITY_ORDER:
		if not table_name in args.tables:
			continue

		table_csv_name = utils.attributes.MAP_TABLE_NAME_TO_CSV.get(table_name)

		# delete the old data
		if args.delete_old:
			print("DELETE FROM {};".format(table_name))
		
		temp_paths = []
		# Execute the parsing function
		for table_csv_path in args.csv_path:
			file_path = Path(table_csv_path)
			if file_path.is_dir():
				file_path = file_path.joinpath(table_csv_name+'.csv')
			
			if not file_path.exists():
				continue
			
			temp_path = utils.csv_files.change_delimiter(file_path, input_separator=args.separator)

			total_data_lines = utils.csv_files.get_line_count_pythonic(temp_path)
			if total_data_lines <= 0:
				if args.verbose:
					print("[{}INFO{}] {}".format(
						colorama.Fore.MAGENTA, colorama.Style.RESET_ALL,"No data lines found. Skipping parallel processing."
					), file=sys.stderr)
				continue
			results = []
			if args.multi_threading:
				args.verbose = False
				args.bug_fixing = False

				chunk_size = math.ceil(total_data_lines / NUM_WORKERS)
				tasks = []
				for i in range(NUM_WORKERS):
					 # +1 to skip lines already processed
					start_line = (i * chunk_size) + 1
					num_lines = min(chunk_size, total_data_lines - (i * chunk_size))
					if num_lines > 0:
						tasks.append((temp_path, table_name, start_line, num_lines, args))
				# collects all return values from worker_parser
				with multiprocessing.Pool(processes=NUM_WORKERS) as pool:
					results = pool.starmap(worker_parser, tasks)
					results = [stmt for sublist in results for stmt in sublist]
			else:
				results = parse(
					table_csv_path=temp_path, 
					table_csv_name=table_csv_name,
					table_name=table_name,
					entry_separator=utils.csv_files.Default_separator, 
					verbose=args.verbose, 
					bug_fixing=args.bug_fixing,
					multi_threading=args.multi_threading
				)

			# Printing new statements to stdout
			if not args.bug_fixing:
				for insert_statement in results:
					print(insert_statement)

			if not args.keep:
				temp_path.unlink()
			else:
				temp_paths.append(temp_path)
		
		if args.keep:
			print('remember to delete the temporary files:', ' '.join(str(p) for p in temp_paths), file=sys.stderr)
