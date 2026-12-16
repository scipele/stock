
// compile in linux:
// g++ prs_intrin.cpp -o prs_intrin -std=c++11

#include <iostream>
#include <fstream>
#include <vector>
#include <sstream>
#include <string>
#include <algorithm>
#include <iomanip>
#include <cstdlib>

struct StockData {
    std::string ticker;
    double intrinsic_value = 0.0;
    std::string updated_date;
    double undervaluation = 0.0;
    double price = 0.0;
    bool found = false;
};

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

int main() {

    std::ifstream raw_data("/home/dev/stock/prs_intrin/input/raw_data.csv");
    std::ifstream ticker_order("/home/dev/stock/prs_intrin/input/ticker_order.csv");

    if (!raw_data.is_open() || !ticker_order.is_open()) {
        std::cerr << "Error opening input files." << std::endl;
        return 1;
    }

    // Read ticker order
    std::vector<StockData> sd;
    std::string line;

    while (std::getline(ticker_order, line)) {
        line = trim(line);
        if (line.empty()) continue;

        StockData s;
        s.ticker = line;
        sd.push_back(s);
    }

    // Parse raw data
    while (std::getline(raw_data, line)) {

        line = trim(line);

        // Find ticker heading
        size_t pos = line.find(" Intrinsic Value");

        if (pos == std::string::npos) continue;

        std::string ticker = trim(line.substr(0, pos));

        // Find matching ticker
        auto it = std::find_if(sd.begin(), sd.end(),
            [&](const StockData& s) {
                return s.ticker == ticker;
            });

        if (it == sd.end()) continue;
        if (ticker == "FLO")
            std::cout << "Found FLO" << std::endl;


        // Read intrinsic value
        if (!std::getline(raw_data, line)) break;
        if (!parse_value(line, it->intrinsic_value)) continue;
        
        // Read updated date
        if (!std::getline(raw_data, line)) break;
        line = trim(line);

        if (line.find("Updated ") == 0)
            it->updated_date = line.substr(8);

        // Skip valuation description
        if (!std::getline(raw_data, line)) break;

        // Skip "Intrinsic Value"
        if (!std::getline(raw_data, line)) break;

        // Skip "Price"
        if (!std::getline(raw_data, line)) break;

        // Read price
        if (!std::getline(raw_data, line)) break;
        if (!parse_value(line, it->price)) continue;

        // Calculate undervaluation
        if (it->intrinsic_value > 0.0) {
            it->undervaluation =
                ((it->intrinsic_value - it->price) /
                  it->intrinsic_value) * 100.0;
        }

        it->found = true;
    }

    // Write clean CSV
    std::ofstream output(
        "/home/dev/stock/prs_intrin/output/stock_intrinsic.csv"
    );

    if (!output.is_open()) {
        std::cerr << "Error opening output file." << std::endl;
        return 1;
    }

    output << "Ticker,Intrinsic_Value,Price\n";

    output << std::fixed << std::setprecision(2);

    for (const auto& s : sd) {

        if (!s.found) continue;

        output << s.ticker << ","
               << s.intrinsic_value << ","
               << s.price << "\n";
    }

    output.close();

    std::cout << "Processed " << sd.size()
              << " tickers." << std::endl;

    std::cout << "Output: output/stock_intrinsic.csv"
              << std::endl;

    return 0;
}
