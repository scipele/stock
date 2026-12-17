//|--------------|-------------------------------------------------------------|
//| Filename     | prs_intrin.cpp                                              |
//| EntryPoint   | main                                                        |
//| Purpose      | parse stock intrinsic value data                            |
//| Inputs       | input files for ticker order and raw data                   |
//| Outputs      | parsed stock intrinsic value data in CSV format             |
//| Dependencies | std C++ libs                                                |
//| By Name,Date | T.Sciple, 2/16/2026                                         |

// compile in linux:
// g++ prs_intrin.cpp -o ../bin/prs_intrin -std=c++11
// run the program after compilation:  ./../bin/prs_intrin

#include <iostream>
#include <fstream>
#include <vector>
#include <sstream>
#include <string>
#include <algorithm>
#include <iomanip>
#include <cstdlib>

// setup a structure to hold stock data
struct StockData {
    std::string ticker;
    double intrinsic_value = 0.0;
    double price = 0.0;
    bool found = false;
};


// const file paths for input and output
const std::string INPUT_ORDER_FILE = "/home/dev/stock/prs_intrin/input/ticker_order.csv";
const std::string RAW_DATA_FILE = "/home/dev/stock/prs_intrin/input/raw_data.csv";
const std::string OUTPUT_FILE = "/home/dev/stock/prs_intrin/output/stock_intrinsic.csv";


//function prototypes:
std::string trim(const std::string& s);
bool parse_value(const std::string& s, double& result);
int parse_matching_ticker_data(const std::string& raw_input_path, std::vector<StockData>& sd);
int write_csv_and_screen(const std::string& output_path, const std::vector<StockData>& sd);
int read_tickers_in_order(const std::string& input_path, std::vector<StockData>& sd);


int main() {

    // instantiate vector for stock data
    std::vector<StockData> sd;

    // read tickers in order
    if (read_tickers_in_order(INPUT_ORDER_FILE, sd) != 0)
        return 1;

    // Parse raw data
    if (parse_matching_ticker_data(RAW_DATA_FILE, sd) != 0)
        return 1;

    // Write clean CSV
    if (write_csv_and_screen(OUTPUT_FILE, sd) != 0)
        return 1;

    return 0;
}


int read_tickers_in_order(const std::string& input_path, std::vector<StockData>& sd) {
    std::ifstream ticker_order(input_path);
    if (!ticker_order.is_open()) {
        std::cerr << "Error opening ticker order file." << std::endl;
        return 1;
    }

    std::string line;
    while (std::getline(ticker_order, line)) {
        line = trim(line);
        if (line.empty()) continue;

        StockData s;
        s.ticker = line;
        sd.push_back(s);
    }

    return 0;
}


int parse_matching_ticker_data(const std::string& raw_input_path, std::vector<StockData>& sd) {

    std::ifstream raw_data(raw_input_path);
    if (!raw_data.is_open()) {
        std::cerr << "Error opening raw data file." << std::endl;
        return 1;
    }

    std::string line;

    while (std::getline(raw_data, line)) {
        const std::string header_suffix = " Intrinsic Value";
        size_t header_pos = line.find(header_suffix);
        if (header_pos == std::string::npos) continue;

        std::string ticker = trim(line.substr(0, header_pos));

        std::string intrinsic_line;
        if (!std::getline(raw_data, intrinsic_line)) break;

        double intrinsic_value = 0.0;
        if (!parse_value(intrinsic_line, intrinsic_value)) continue;

        std::string detail_line;
        bool has_price = false;
        double price = 0.0;
        while (std::getline(raw_data, detail_line)) {
            if (trim(detail_line) == "Price") {
                std::string price_line;
                if (!std::getline(raw_data, price_line)) break;
                has_price = parse_value(price_line, price);
                break;
            }
        }

        if (!has_price) continue;

        for (auto& s : sd) {
            if (s.ticker == ticker) {
                s.intrinsic_value = intrinsic_value;
                s.price = price;
                s.found = true;
                break;
            }
        }
    }

    return 0;
}


int write_csv_and_screen(const std::string& output_path, const std::vector<StockData>& sd) {
    
    std::ofstream output(output_path);
    if (!output.is_open()) {
        std::cerr << "Error opening output file." << std::endl;
        return 1;
    }
    output << "Indx,Ticker,Intrinsic_Value,Price,Found\n";
    std::cout << "Indx,Ticker,Intrinsic_Value,Price,Found\n";

    output << std::fixed << std::setprecision(2);
    std::cout << std::fixed << std::setprecision(2);

    int indx=0;
    int data_found_count = 0;
    for (const auto& s : sd) {
        ++indx;
        // send to csv file
        output  << indx << ","
                << s.ticker << ","
                << s.intrinsic_value << ","
                << s.price << ","
                << std::boolalpha << s.found << "\n";

        // also print to screen
        std::cout << indx << ","
                  << s.ticker << ","
                  << s.intrinsic_value << ","
                  << s.price << ","
                  << std::boolalpha << s.found << "\n";
        if (s.found) ++data_found_count;
    }

    std::cout << "\nData found for " << data_found_count
              << " out of " << sd.size() << " tickers." << "\n\n";

    std::cout << "Output File Saved to: " << output_path << "\n" << std::endl;

    output.close();
    return 0;
}



// Helper: trim leading/trailing whitespace
std::string trim(const std::string& s) {
    size_t start = s.find_first_not_of(" \t\r\n");
    if (start == std::string::npos) return "";
    size_t end = s.find_last_not_of(" \t\r\n");
    return s.substr(start, end - start + 1);
}

// Convert dollar value to double
bool parse_value(const std::string& s, double& result) {
    std::string value = trim(s);

    if (!value.empty() && value[0] == '$')
        value.erase(0, 1);

    if (value.empty()) return false;

    try {
        size_t pos;
        result = std::stod(value, &pos);
        return pos == value.size();
    }
    catch (...) {
        return false;
    }
}
