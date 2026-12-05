#!/bin/bash

failedtests=0
exec="../../obj/main/release/asterix"
execd="../../obj/main/debug/asterix"
config="../config/asterix.ini"

# raw file input stamps the records with the wall-clock time: "mask" as 4th argument of test_compare
mask_time () {
	sed -E 's/("timestamp":)[0-9.]+/\1T/g; s/(Timestamp: )[0-9.]+/\1T/g'
}

test_compare () {
	result=$($2)
	if [ "$4" == "mask" ]; then
	  result=$(echo "$result" | mask_time)
	fi
	expected=$(cat $3)

	if [ "$result" == "$expected" ]; then
	  echo "OK      " $1
	else
	  echo "Failed  " $1
	  diff <(echo "$expected") <(echo "$result") | head -20 | sed 's/^/        /'
	  failedtests=$[$failedtests +1]
	fi
}

test_output () {
  $2 > valgrind.result 2>&1
	result=$?
	expected=$3

	if [ "$result" == "$expected" ]; then
	  echo "OK      " $1
	else
	  echo "Failed  " $1
	  failedtests=$[$failedtests +1]
	fi
}


test_compare "Test filter" "$exec -d $config -L" "../sample_output/filter.txt"
test_compare "Test json CAT_062_065" "$exec -d $config -P -j -f ../sample_data/cat_062_065.pcap" "../sample_output/cat_062_065_json.txt"
test_compare "Test jsonx CAT_062_065" "$exec -d $config -P -jx -f ../sample_data/cat_062_065.pcap" "../sample_output/cat_062_065_jsonx.txt"
test_compare "Test json CAT_001_002" "$exec -d $config -R -j -f ../sample_data/cat_001_002.pcap -LF ../sample_output/filter.txt" "../sample_output/cat_001_002_json.txt"
test_compare "Test jsonh CAT_001_002" "$exec -d $config -R -jh -f ../sample_data/cat_001_002.pcap -LF ../sample_output/filter.txt" "../sample_output/cat_001_002_jsonh.txt"
test_compare "Test xml CAT_001_002" "$exec -d $config -R -x -f ../sample_data/cat_001_002.pcap -LF ../sample_output/filter.txt" "../sample_output/cat_001_002.xml"
test_compare "Test txt CAT_001_002" "$exec -d $config -R -f ../sample_data/cat_001_002.pcap -LF ../sample_output/filter.txt" "../sample_output/cat_001_002.txt"
test_compare "Test line CAT_001_002" "$exec -d $config -R -l -f ../sample_data/cat_001_002.pcap -LF ../sample_output/filter.txt" "../sample_output/cat_001_002_line.txt"
test_compare "Test filtered txt CAT_034_048" "$exec -d $config -P -f ../sample_data/cat_034_048.pcap -LF ../sample_output/filter.txt" "../sample_output/cat_034_048_filtered.txt"
test_compare "Test unfiltered txt CAT_034_048" "$exec -d $config -P -f ../sample_data/cat_034_048.pcap" "../sample_output/cat_034_048.txt"
test_compare "Test GPS parsing" "$exec -d $config -G -f ../sample_data/parsegps.gps" "../sample_output/parsegps.txt"
test_compare "Test json CAT048 RE" "$exec -d $config -j -f ../sample_data/cat048_ire.ast" "../sample_output/cat048_ire_json.txt" mask
test_compare "Test txt CAT048 RE" "$exec -d $config -f ../sample_data/cat048_ire.ast" "../sample_output/cat048_ire.txt" mask


#test_output  "Test Memory leak with valgrind" "valgrind --leak-check=full --show-leak-kinds=all --error-exitcode=1 $execd -P -d $config -f ../sample_data/cat_062_065.pcap -jh" "0"
test_output  "Test Memory leak with valgrind (1)" "valgrind --leak-check=full --error-exitcode=1 $execd -P -d $config -f ../sample_data/cat_062_065.pcap -jh" "0"
test_output  "Test Memory leak with valgrind (2)" "valgrind --leak-check=full --error-exitcode=1 $execd -G -d $config -f ../sample_data/parsegps.gps -jh" "0"
test_output  "Test Memory leak with valgrind (3)" "valgrind --leak-check=full --error-exitcode=1 $execd -d $config -f ../sample_data/cat048_ire.ast -jh" "0"


if [ "$failedtests" == "0" ]; then
  echo "All tests OK"
  exit 0
else
  echo $failedtests " tests failed."
  exit 1
fi
