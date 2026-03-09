import csv
from pathlib import Path
import tempfile
from typing import Union
import argparse

Default_separator = ';'

def change_delimiter(input_path:Union[str, Path], input_separator:str=',', out_separator:str=Default_separator)-> Path:
	"""
	Reads a CSV file from input_path and writes the data to a new 
	temporary file using the specified out_separator.

	Args:
		input_path: Path to the source CSV file.
		input_separator: The delimiter used in the input file (default: ',').
		out_separator: The delimiter to use in the output file (default: ';').

	Returns:
		Path: The pathlib.Path object for the temporary output file.
	"""
	in_file = open(input_path, 'r', newline='', encoding='utf-8')
	reader = csv.reader(in_file, delimiter=input_separator)
	out_file = tempfile.NamedTemporaryFile(
		mode='w', newline='', encoding='utf-8', delete=False
	)
	writer = csv.writer(out_file, delimiter=out_separator)
	
	for row in reader:
		writer.writerow(row)
	
	temp_path = Path(out_file.name)
	in_file.close()
	out_file.close()
	return temp_path


def get_line_count_pythonic(filepath: Path) -> int:
	"""
	Count file lines
	"""
	count = 0
	chunk_size = 1024**2
	f= open(filepath, 'rb')
	while chunk := f.read(chunk_size):
		count += chunk.count(b'\n')
	f.close()
	return max(0, count - 1)


if (__name__ == "__main__"):
	# Define and parse command-line arguments
	parser = argparse.ArgumentParser(
		description="Reads CSV files, changes the separator to ';', and creates temporary files for processing."
	)
	parser.add_argument("csv_path", nargs='+',
		help="Path(s) to the input CSV file(s) (e.g., listings_1.csv listings_2.csv).")
	parser.add_argument("-s", "--separator", default=',', 
		help="Entry separator used in the input CSV. Default is ','.")
	parser.add_argument("-k", "--keep", action="store_true",  default=False,
		help="Keep temporary files")

	args = parser.parse_args()
	temp_paths = []
	# List to track all created temporary files for final cleanup
	for input_csv_path_str in args.csv_path:
		input_path = Path(input_csv_path_str)

		temp_path = change_delimiter(
			input_path=input_path, 
			input_separator=args.separator, 
			out_separator=Default_separator
		)
		temp_paths.append(temp_path)
		print(input_path, ' --> ', temp_path)
		if (not args.keep):
			temp_path.unlink()
   
	if (args.keep):
		print('remember to delete the temporary files', temp_paths)
