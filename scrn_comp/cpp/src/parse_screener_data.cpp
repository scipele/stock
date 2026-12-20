#include <iostream>
#include <fstream>
#include <string>
#include <vector>

std::vector<std::string> screener_names_found;

const std::string INPUT_DATA = "/home/dev/stock/scrn_comp/input/screener_data.csv";

// function prototypes
int read_screener_names_found(std::ifstream& infile);
bool matches_screener_naming_pattern(const std::string& str);
bool field_names_match_pattern(const std::string& str, int line_number);

int main()
{
    std::cout << "Reading screener names found in the input data..." << std::endl;
    std::ifstream infile(INPUT_DATA);
    read_screener_names_found(infile);

    infile.close();

    return 0;
}


int read_screener_names_found(std::ifstream& infile) {
    if (!infile.is_open()) {
        std::cerr << "Error opening file: " << INPUT_DATA << std::endl;
        return -1;
    }

    std::string line;
    while (std::getline(infile, line)) {
        int field_match_count = 0;
        bool all_fields_match = false;
        if (matches_screener_naming_pattern(line)) {
            screener_names_found.push_back(line);
            std::cout   << "Found screener name: " << line << ":\n"
                        << "\t- Matching fields: ";

            std::getline(infile, line);  // skip the line that follows the screener name
            for (int i = 0; i < 11; ++i) {
                std::getline(infile, line);
                if (field_names_match_pattern(line, i)) {
                    if (i < 10)
                        std::cout << i << ",";
                    else
                        std::cout << i << std::endl;
                    // std::cout << "Line " << i << " matches " << std::endl;
                    ++field_match_count;
                } else {
                    std::cout << "\tField names do not match pattern: " << line << std::endl;
                    all_fields_match = false;
                }
            }

            if (field_match_count == 11) {
                all_fields_match = true;
                std::cout << "\t- All fields matched for screener " << std::endl;
            } else {
                all_fields_match = false;
                std::cout << "\t- Not all fields matched for screener " << std::endl;
            }
        }
    }

    return 0;
}


bool matches_screener_naming_pattern(const std::string& str) {
    // Look for names in the following form within the text file: 'v##_'
    const std::string PREFIX = "v";
    const std::string CHAR_FOURTH = "_";

    if (str[0] != PREFIX[0]) return false;
    if (!isdigit(str[1])) return false;
    if (!isdigit(str[2])) return false;
    if (str[3] != CHAR_FOURTH[0]) return false;
    return true;
}


bool field_names_match_pattern(const std::string& str, int line_number) {
    
    std::string pattern[11];

    pattern[0] = "Company\tMarket Cap\tLast Price\tMispricing";
    pattern[1] = "Intrinsic Value (Base Case)";
    pattern[2] = "P/E\tP/E";
    pattern[3] = "1-Y Forward";
    pattern[4] = "Solvency Score\tDebt to Equity\tCurrent Ratio\tProfitability Score\tROE\tROIC\tNet Margin\tNet Margin";
    pattern[5] = "3Y Average";
    pattern[6] = "FCF Margin\tEPS (Diluted)";
    pattern[7] = "1-Y Est. CAGR";
    pattern[8] = "EPS (Diluted)";
    pattern[9] = "3-Y CAGR";
    pattern[10] = "Share Buyback Yield\tDividend Yield\tEconomic Moat";

    if (str == pattern[line_number]) {
        return true;
    } else {
        // debug print
        std::cout   << "Checking line " << line_number << " vs Expected pattern:\n"
                    << str << "\n"
                    << pattern[line_number]
                    << std::endl;
    }
    std::cerr << "Line " << line_number << " does not match the expected pattern: " << str << std::endl;
    return false;
}