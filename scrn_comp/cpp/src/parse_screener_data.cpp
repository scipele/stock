// compile with: g++ -std=c++17 -o ../bin/parse_screener_data parse_screener_data.cpp

#include <iostream>
#include <fstream>
#include <string>
#include <vector>
#include <iomanip>
#include <sstream>
#include <algorithm>
#include <cctype>
#include <limits>
#include <cmath>
#include <array>
#include <stdexcept>
#include <unordered_map>


struct ScreenerData {
    int record_index;
    std::string screener_index_str;
    std::string stock_exchange;
    std::string ticker;
    std::string company;
    double market_cap;
    double last_price;
    std::string currency;
    double price_change;
    double mispricing;
    double p_e_current;
    double p_e_forward;
    double solvency_score;
    double debt_to_equity;
    double current_ratio;
    double profitability_score;
    double roe;
    double roic;
    double net_margin_current;
    double net_margin_3yr_avg;
    double fcf_margin;
    double eps_diluted_1yr;
    double eps_diluted_3yr;
    double share_buyback_yield;
    double dividend_yield;
    std::string economic_moat;
};

struct ScreenerScore {
    std::string ticker;

    // Component scores (0-100)
    double scr_debt_to_equity;
    double scr_solvency;
    double scr_current_ratio;
    double scr_profitability;
    double scr_roe;
    double scr_roic;
    double scr_net_margin;
    double scr_fcf_margin;
    double scr_mispricing;
    double scr_eps_growth;
    double scr_dividend_yield;
    double scr_buyback_yield;
    double scr_economic_moat;

    // Final weighted scores
    double scoring_algoritm_low_div;
    double scoring_algoritm_high_div;
};

struct ScoringWeights {
    std::vector<double> low_div;
    std::vector<double> high_div;
};


// function prototypes
int read_screener_names_found(
    std::ifstream& infile,
    std::vector<std::string>& screener_names_found,
    std::vector<ScreenerData>& screener_data);

bool matches_screener_naming_pattern(const std::string& str);
bool field_names_match_pattern(const std::string& str);

bool parse_screener_data(std::ifstream& infile,
                         std::vector<ScreenerData>& screener_data,
                         int& screener_count,
                         int& record_index,
                         std::unordered_map<std::string, int>& current_tickers);

double parse_mispricing(std::string str);

double parse_market_cap(std::string str);

std::string trim(const std::string& str);
void parse_exchange_and_ticker(const std::string& exchange_ticker, std::string& stock_exchange, std::string& ticker);

double parse_number(const std::string& str);

void write_clean_csv(const std::string& filename,
                     const std::vector<ScreenerData>& screener_data,
                     const std::vector<ScreenerScore>& screener_scores);
std::string csv_escape(const std::string& value);

double score_linear(double value, double minimum, double maximum);
double score_linear_inverse(double value,double minimum,double maximum);
double score_logarithmic(double value,double maximum);
double score_debt_to_equity(double value);
double score_solvency(double value);
double score_current_ratio(double value);
double score_profitability(double value);
double score_roe(double value);
double score_roic(double value);
double score_net_margin(double value);
double score_fcf_margin(double value);  
double score_mispricing(double value);
double score_eps_growth(double value);
double score_dividend_yield(double value);
double score_buyback_yield(double value);
ScreenerScore calculate_component_scores(const ScreenerData& data);
double calculate_weighted_score(const ScreenerScore& score, const std::vector<double>& weights);
ScoringWeights load_scoring_weights(const std::string& filename);
const ScoringWeights& get_scoring_weights();
double scoring_algoritm_low_div(const ScreenerScore& score);
double scoring_algoritm_high_div(const ScreenerScore& score);
double score_economic_moat(const std::string& value);
std::string market_cap_to_string(double value);

int main() {
    const std::string INPUT_DATA ="/home/dev/stock/scrn_comp/input/screener_data.csv";
    const std::string OUTPUT_DATA ="/home/dev/stock/scrn_comp/output/clean_screener_data.csv";

    std::vector<std::string> screener_names_found;
    std::vector<ScreenerData> screener_data;
    std::vector<ScreenerScore> screener_scores;

    std::cout << "Reading screener names found in the input data:" << std::endl;
    // Load and validate scoring weights once at startup.
    get_scoring_weights();

    std::ifstream infile(INPUT_DATA);
    read_screener_names_found(infile, screener_names_found, screener_data);
    infile.close();

    for (const auto& data : screener_data) {
        screener_scores.push_back(calculate_component_scores(data));
    }
    write_clean_csv(OUTPUT_DATA, screener_data, screener_scores);
    std::cout << "Total scores calculated: " << screener_scores.size() << std::endl;
    std::cout << "Total records parsed: " << screener_data.size() << std::endl;
    std::cout << "Total screeners found: " << screener_names_found.size() << std::endl;

    return 0;
}



int read_screener_names_found(std::ifstream& infile,

    std::vector<std::string>& screener_names_found, std::vector<ScreenerData>& screener_data) {
    std::unordered_map<std::string, int> current_tickers;

    int record_index = 0;
    if (!infile.is_open()) {
        std::cerr << "Error opening file." << std::endl;
        return -1;
    }

    // Detailed per-screener progress logging (disabled for cleaner summary output).
    // std::cout << std::left << std::setw(45) << "Found screener name" << "Fields Matched" << std::endl;

    std::string line;
    int screener_count = 0;
    
    while (std::getline(infile, line)) {
        line = trim(line);

        if (matches_screener_naming_pattern(line)) {
            screener_names_found.push_back(line);
            // std::cout << std::left << std::setw(45) << line;

            bool field_header_found = false;
            while (std::getline(infile, line)) {
                line = trim(line);

                if (line.find("SECTION_BREAK") != std::string::npos) {
                    break;
                }

                if (field_names_match_pattern(line)) {
                    field_header_found = true;
                    break;
                }
            }

            if (field_header_found) {
                // std::cout << "Yes" << std::endl;
                ++screener_count;
                // Parse all company records for this screener
                if (!parse_screener_data(infile, screener_data, screener_count, record_index, current_tickers)) {
                    break;
                }
            } else {
                // std::cout << "\tCould not find Company header after screener name." << std::endl;
                // std::cout << "No" << std::endl;
            }
        }
    }

    return 0;
}


bool matches_screener_naming_pattern(const std::string& str) {
    // Look for names in the following form within the text file: 'v##_'
    const std::string PREFIX = "v";
    const std::string CHAR_FOURTH = "_";

    if (str.length() < 4) return false;
    if (str[0] != PREFIX[0]) return false;
    if (!isdigit(str[1])) return false;
    if (!isdigit(str[2])) return false;
    if (str[3] != CHAR_FOURTH[0]) return false;
    return true;
}


bool field_names_match_pattern(const std::string& str) {
    return str.rfind("Company\t", 0) == 0;
}


bool parse_screener_data(
    std::ifstream& infile,
    std::vector<ScreenerData>& screener_data,
    int& screener_count,
    int& record_index,
    std::unordered_map<std::string, int>& current_tickers)
    {
    constexpr char SCREENER_INDEX_DELIMITER = '|';
    std::string line;

    auto is_section_break_line = [](const std::string& value) {
        return value.find("SECTION_BREAK") != std::string::npos;
    };

    auto is_separator_line = [](const std::string& value) {
        return !value.empty() && value.find_first_not_of('*') == std::string::npos;
    };

    auto read_next_non_empty_line = [&](std::string& out_line) -> bool {
        while (std::getline(infile, out_line)) {
            out_line = trim(out_line);
            if (out_line.empty()) {
                continue;
            }
            if (is_separator_line(out_line)) {
                continue;
            }
            return true;
        }
        return false;
    };

    while (std::getline(infile, line)) {

        line = trim(line);

        // Stop at section break
        if (is_section_break_line(line)) {
            return true;
        }

        if (line.empty() || is_separator_line(line)) {
            continue;
        }

        ScreenerData data;
        data.company = line;

        // New software export uses consistent line breaks for per-stock fields.
        // After company name, collect 21 scalar fields in order.
        std::vector<std::string> fields;
        fields.reserve(21);
        for (int i = 0; i < 21; ++i) {
            std::string value;
            if (!read_next_non_empty_line(value)) {
                return false;
            }

            if (is_section_break_line(value)) {
                std::cerr << "Unexpected section break while parsing record for company: "
                          << data.company << std::endl;
                return false;
            }

            fields.push_back(value);
        }

        if (fields.size() != 21) {
            std::cerr << "Incorrect field count for "
                      << data.company << ": "
                      << fields.size() << std::endl;
            return false;
        }

        try {
            parse_exchange_and_ticker(fields[0], data.stock_exchange, data.ticker);
            data.screener_index_str  = std::to_string(screener_count);
            data.mispricing          = parse_mispricing(fields[1]);
            data.market_cap          = parse_market_cap(fields[2]);
            data.currency            = (fields[3].find("AU$") != std::string::npos) ? "AUD" : "USD";
            data.last_price          = parse_number(fields[3]);
            data.price_change        = parse_number(fields[4]);

            data.p_e_current         = parse_number(fields[5]);
            data.p_e_forward         = parse_number(fields[6]);
            data.solvency_score      = parse_number(fields[7]);
            data.debt_to_equity      = parse_number(fields[8]);
            data.current_ratio       = parse_number(fields[9]);
            data.profitability_score = parse_number(fields[10]);

            data.roe                 = parse_number(fields[11]);
            data.roic                = parse_number(fields[12]);
            data.net_margin_current  = parse_number(fields[13]);
            data.net_margin_3yr_avg  = parse_number(fields[14]);
            data.fcf_margin          = parse_number(fields[15]);

            data.eps_diluted_1yr     = parse_number(fields[16]);
            data.eps_diluted_3yr     = parse_number(fields[17]);

            data.share_buyback_yield = parse_number(fields[18]);
            data.dividend_yield      = parse_number(fields[19]);

            data.economic_moat       = fields[20];
        }
        catch (const std::exception& e) {
            std::cerr << "Error parsing " << data.ticker
                      << ": " << e.what() << std::endl;
            return false;
        }

        // See if this ticker has already been encountered in this run.
        std::string ticker_key = data.stock_exchange + ":" + data.ticker;
        auto existing_it = current_tickers.find(ticker_key);
        if (existing_it != current_tickers.end()) {
            // Detailed duplicate log (disabled for cleaner summary output).
            // std::cerr << "Duplicate ticker found: " << data.ticker << std::endl;

            int existing_data_index = existing_it->second;
            if (existing_data_index < 0 ||
                static_cast<size_t>(existing_data_index) >= screener_data.size()) {
                std::cerr << "Invalid existing data index for ticker " << data.ticker
                          << ": " << existing_data_index << std::endl;
                return false;
            }

            ScreenerData& existing_data = screener_data[existing_data_index];
            std::string screener_index = std::to_string(screener_count);

            std::stringstream existing_indexes_stream(existing_data.screener_index_str);
            std::string existing_index_token;
            bool screener_index_already_recorded = false;

            while (std::getline(existing_indexes_stream, existing_index_token, SCREENER_INDEX_DELIMITER)) {
                if (trim(existing_index_token) == screener_index) {
                    screener_index_already_recorded = true;
                    break;
                }
            }

            if (!screener_index_already_recorded) {
                if (!existing_data.screener_index_str.empty()) {
                    existing_data.screener_index_str += SCREENER_INDEX_DELIMITER;
                }
                existing_data.screener_index_str += screener_index;
            }

            continue;
        }

        ++record_index;
        data.record_index = record_index;
        current_tickers[ticker_key] = static_cast<int>(screener_data.size());

        // Store completed company record
        screener_data.push_back(data);
        
    }
    return false;  // End of file reached
}


double parse_mispricing(std::string str) {
    std::string lower = str;

    std::transform(lower.begin(), lower.end(), lower.begin(),
        [](unsigned char c) { return std::tolower(c); });

    if (lower.find("fairly valued") != std::string::npos) {
        return 0.0;
    }

    if (lower.find("no data") != std::string::npos) {
        return std::numeric_limits<double>::quiet_NaN();
    }

    double value = parse_number(str);

    if (lower.find("undervalued") != std::string::npos) {
        return -std::abs(value);
    }

    if (lower.find("overvalued") != std::string::npos) {
        return std::abs(value);
    }

    return value;
}


double parse_market_cap(std::string str) {
    str = trim(str);

    double multiplier = 1.0;

    if (!str.empty()) {
        char suffix = std::toupper(str.back());

        if (suffix == 'B') {
            multiplier = 1000000000.0;
            str.pop_back();
        } else if (suffix == 'M') {
            multiplier = 1000000.0;
            str.pop_back();
        } else if (suffix == 'T') {
            multiplier = 1000000000000.0;
            str.pop_back();
        }
    }

    return parse_number(str) * multiplier;
}

void parse_exchange_and_ticker(const std::string& exchange_ticker, std::string& stock_exchange, std::string& ticker) {
    std::string value = trim(exchange_ticker);
    size_t separator = value.find(':');

    if (separator == std::string::npos) {
        stock_exchange.clear();
        ticker = value;
        return;
    }

    stock_exchange = trim(value.substr(0, separator));
    ticker = trim(value.substr(separator + 1));
}


std::string trim(const std::string& str) {
    size_t first = str.find_first_not_of(" \t\r\n");
    if (first == std::string::npos) return "";

    size_t last = str.find_last_not_of(" \t\r\n");
    return str.substr(first, last - first + 1);
}


double parse_number(const std::string& str) {
    std::string value = trim(str);

    if (value.empty()) {
        return std::numeric_limits<double>::quiet_NaN();
    }

    std::string lower = value;
    std::transform(lower.begin(), lower.end(), lower.begin(),
        [](unsigned char c) { return static_cast<char>(std::tolower(c)); });

    if (lower == "n/a" || lower == "no data") {
        return std::numeric_limits<double>::quiet_NaN();
    }

    const std::string unicode_minus = u8"−";
    size_t minus_pos = value.find(unicode_minus);
    while (minus_pos != std::string::npos) {
        value.replace(minus_pos, unicode_minus.size(), "-");
        minus_pos = value.find(unicode_minus, minus_pos + 1);
    }

    if (value.find("AU$") == 0) {
        value.erase(0, 3);
    }

    value.erase(std::remove(value.begin(), value.end(), ','), value.end());
    value.erase(std::remove(value.begin(), value.end(), '$'), value.end());
    value.erase(std::remove(value.begin(), value.end(), '%'), value.end());

    return std::stod(value);
}


std::string csv_escape(const std::string& value) {
    std::string result = value;

    if (result.find_first_of(",\"\n\r") != std::string::npos) {
        size_t pos = 0;

        while ((pos = result.find('"', pos)) != std::string::npos) {
            result.insert(pos, 1, '"');
            pos += 2;
        }

        result = "\"" + result + "\"";
    }

    return result;
}


std::string csv_quote_always(const std::string& value) {
    std::string result = value;
    size_t pos = 0;

    while ((pos = result.find('"', pos)) != std::string::npos) {
        result.insert(pos, 1, '"');
        pos += 2;
    }

    return "\"" + result + "\"";
}


ScoringWeights load_scoring_weights(const std::string& filename) {
    constexpr size_t EXPECTED_COMPONENT_COUNT = 13;
    const std::array<std::string, EXPECTED_COMPONENT_COUNT> expected_categories = {
        "wt_debt_to_equity",
        "wt_solvency",
        "wt_current_ratio",
        "wt_profitability",
        "wt_roe",
        "wt_roic",
        "wt_net_margin",
        "wt_fcf_margin",
        "wt_mispricing",
        "wt_eps_growth",
        "wt_dividend_yield",
        "wt_buyback_yield",
        "wt_economic_moat"
    };

    std::ifstream infile(filename);
    if (!infile.is_open()) {
        throw std::runtime_error("Unable to open scoring basis file: " + filename);
    }

    std::string line;
    if (!std::getline(infile, line)) {
        throw std::runtime_error("Scoring basis file is empty: " + filename);
    }

    std::stringstream header_stream(line);
    std::vector<std::string> headers;
    std::string token;
    while (std::getline(header_stream, token, ',')) {
        headers.push_back(token);
    }

    if (headers.size() != 3 ||
        headers[0] != "src_categ" ||
        headers[1] != "low_div" ||
        headers[2] != "high_div") {
        throw std::runtime_error(
            "Invalid scoring basis header in " + filename +
            ". Expected: src_categ,low_div,high_div");
    }

    ScoringWeights weights;
    weights.low_div.reserve(EXPECTED_COMPONENT_COUNT);
    weights.high_div.reserve(EXPECTED_COMPONENT_COUNT);

    size_t row_index = 0;
    while (std::getline(infile, line)) {
        if (line.empty()) {
            continue;
        }

        std::stringstream row_stream(line);
        std::vector<std::string> row_fields;
        while (std::getline(row_stream, token, ',')) {
            row_fields.push_back(token);
        }

        if (row_fields.size() != 3) {
            throw std::runtime_error(
                "Invalid scoring row format at line " + std::to_string(row_index + 2) +
                " in " + filename);
        }

        if (row_index >= EXPECTED_COMPONENT_COUNT) {
            throw std::runtime_error(
                "Too many scoring rows in " + filename +
                ". Expected exactly " + std::to_string(EXPECTED_COMPONENT_COUNT));
        }

        if (row_fields[0] != expected_categories[row_index]) {
            throw std::runtime_error(
                "Scoring category mismatch at line " + std::to_string(row_index + 2) +
                " in " + filename + ". Expected '" + expected_categories[row_index] +
                "', got '" + row_fields[0] + "'");
        }

        try {
            weights.low_div.push_back(std::stod(row_fields[1]));
            weights.high_div.push_back(std::stod(row_fields[2]));
        } catch (const std::exception& e) {
            throw std::runtime_error(
                "Invalid numeric value at line " + std::to_string(row_index + 2) +
                " in " + filename + ": " + e.what());
        }

        ++row_index;
    }

    if (row_index != EXPECTED_COMPONENT_COUNT) {
        throw std::runtime_error(
            "Missing scoring rows in " + filename +
            ". Expected " + std::to_string(EXPECTED_COMPONENT_COUNT) +
            ", found " + std::to_string(row_index));
    }

    return weights;
}

const ScoringWeights& get_scoring_weights() {
    static const std::string SCORING_BASIS =
        "/home/dev/stock/scrn_comp/input/scoring_basis.csv";
    static const ScoringWeights weights = load_scoring_weights(SCORING_BASIS);
    return weights;
}



void write_clean_csv(
    const std::string& filename,
    const std::vector<ScreenerData>& screener_data,
    const std::vector<ScreenerScore>& screener_scores) {

    if (screener_data.size() != screener_scores.size()) {
        std::cerr << "Error: Data and score vector sizes do not match."
                  << std::endl;
        return;
    }

    std::ofstream outfile(filename);

    if (!outfile.is_open()) {
        std::cerr << "Error opening output file: "
                  << filename << std::endl;
        return;
    }

    outfile << std::fixed << std::setprecision(2);

    // CSV header
    outfile
        << "Stock_Exchange,Ticker,Company,screener_index_str,Market_Cap,Last_Price,Currency,"
        << "Price_Change,Mispricing,PE_Current,PE_Forward,"
        << "Solvency_Score,Debt_To_Equity,Current_Ratio,"
        << "Profitability_Score,ROE,ROIC,Net_Margin_Current,"
        << "Net_Margin_3yr_Avg,FCF_Margin,EPS_Diluted_1yr,"
        << "EPS_Diluted_3yr,Share_Buyback_Yield,Dividend_Yield,"
        << "Economic_Moat,"

        // Component scores
        << "scr_debt_to_equity,"
        << "scr_solvency,"
        << "scr_current_ratio,"
        << "scr_profitability,"
        << "scr_roe,"
        << "scr_roic,"
        << "scr_net_margin,"
        << "scr_fcf_margin,"
        << "scr_mispricing,"
        << "scr_eps_growth,"
        << "scr_dividend_yield,"
        << "scr_buyback_yield,"
        << "scr_economic_moat,"

        // Final algorithm scores
        << "scoring_algoritm_low_div,"
        << "scoring_algoritm_high_div\n";

    // Write company records and scores
    for (size_t i = 0; i < screener_data.size(); ++i) {

        const auto& data = screener_data[i];
        const auto& score = screener_scores[i];

        outfile
            << csv_escape(data.stock_exchange) << ","
            << csv_escape(data.ticker) << ","
            << csv_escape(data.company) << ","
            << csv_quote_always(data.screener_index_str) << ","
            << market_cap_to_string(data.market_cap) << ","
            << data.last_price << ","
            << data.currency << ","
            << data.price_change << ","
            << data.mispricing << ","
            << data.p_e_current << ","
            << data.p_e_forward << ","
            << data.solvency_score << ","
            << data.debt_to_equity << ","
            << data.current_ratio << ","
            << data.profitability_score << ","
            << data.roe << ","
            << data.roic << ","
            << data.net_margin_current << ","
            << data.net_margin_3yr_avg << ","
            << data.fcf_margin << ","
            << data.eps_diluted_1yr << ","
            << data.eps_diluted_3yr << ","
            << data.share_buyback_yield << ","
            << data.dividend_yield << ","
            << csv_escape(data.economic_moat) << ",";

        // Component scores
        outfile
            << score.scr_debt_to_equity << ","
            << score.scr_solvency << ","
            << score.scr_current_ratio << ","
            << score.scr_profitability << ","
            << score.scr_roe << ","
            << score.scr_roic << ","
            << score.scr_net_margin << ","
            << score.scr_fcf_margin << ","
            << score.scr_mispricing << ","
            << score.scr_eps_growth << ","
            << score.scr_dividend_yield << ","
            << score.scr_buyback_yield << ","
            << score.scr_economic_moat << ","

            // Final scores
            << score.scoring_algoritm_low_div << ","
            << score.scoring_algoritm_high_div << "\n";
    }

    outfile.close();

    std::cout << "\nClean CSV written: " << filename
              << "\nRecords written: " << screener_data.size()
              << std::endl;
}


// Linear scoring: lower value = 0, higher value = 100
double score_linear(double value, double minimum, double maximum) {

    if (std::isnan(value))
        return std::numeric_limits<double>::quiet_NaN();

    if (value <= minimum) return 0.0;
    if (value >= maximum) return 100.0;

    return ((value - minimum) / (maximum - minimum)) * 100.0;
}


// Inverse linear scoring: lower value = 100, higher value = 0
double score_linear_inverse(double value, double minimum, double maximum) {

    if (std::isnan(value))
        return std::numeric_limits<double>::quiet_NaN();

    if (value <= minimum) return 100.0;
    if (value >= maximum) return 0.0;

    return ((maximum - value) / (maximum - minimum)) * 100.0;
}


// Logarithmic scoring: rewards improvements but with diminishing returns
double score_logarithmic(double value, double maximum) {

    if (std::isnan(value))
        return std::numeric_limits<double>::quiet_NaN();

    if (value <= 0.0) return 0.0;
    if (value >= maximum) return 100.0;

    return (std::log1p(value) / std::log1p(maximum)) * 100.0;
}


double score_debt_to_equity(double value) {
    return score_linear_inverse(value, 0.5, 1.5);
}


double score_solvency(double value) {
    return score_linear(value, 0.0, 100.0);
}


double score_current_ratio(double value) {
    if (std::isnan(value))
        return std::numeric_limits<double>::quiet_NaN();

    if (value >= 2.0) return 100.0;

    // 1.5 -> 90, 2.0 -> 100
    if (value >= 1.5) {
        return 90.0 + ((value - 1.5) / (2.0 - 1.5)) * 10.0;
    }

    // Below 1.5: scale down from 90.
    // 0.5 -> 0, 1.5 -> 90
    if (value <= 0.5) return 0.0;
    return ((value - 0.5) / (1.5 - 0.5)) * 90.0;
}


double score_profitability(double value) {
    return score_linear(value, 0.0, 100.0);
}


double score_roe(double value) {
    return score_linear(value, 0.0, 25.0);
}


double score_roic(double value) {
    return score_linear(value, 0.0, 20.0);
}


double score_net_margin(double value) {
    return score_linear(value, 0.0, 30.0);
}


double score_fcf_margin(double value) {
    return score_linear(value, -20.0, 25.0);
}


double score_mispricing(double value) {
    return score_linear_inverse(value, -40.0, 10.0);
}


double score_eps_growth(double eps_1yr, double eps_3yr) {
    // 1. Score each metric independently on your 0% to 30% scale
    double score_1yr = score_linear(eps_1yr, 0.0, 30.0);
    double score_3yr = score_linear(eps_3yr, 0.0, 30.0);

    bool valid_1yr = !std::isnan(score_1yr);
    bool valid_3yr = !std::isnan(score_3yr);

    // If both are missing, return NaN
    if (!valid_1yr && !valid_3yr) {
        return std::numeric_limits<double>::quiet_NaN();
    }

    // Fallback if only one metric is valid (no acceleration comparison possible)
    if (!valid_1yr) return score_3yr;
    if (!valid_3yr) return score_1yr;

    // 2. Base weighted blend: 60% 3-year consistency, 40% 1-year trajectory
    constexpr double weight_1yr = 0.40;
    constexpr double weight_3yr = 0.60;
    double base_score = (score_1yr * weight_1yr) + (score_3yr * weight_3yr);

    // 3. Acceleration bonus: reward when 1-year growth outpaces 3-year growth
    // Adds 0.5 points per 1% of acceleration, capped at +10.0 points
    double bonus = 0.0;
    if (eps_1yr > eps_3yr && eps_1yr > 0.0) {
        constexpr double bonus_per_pct = 0.5;
        constexpr double max_bonus = 10.0;
        double acceleration_pct = eps_1yr - eps_3yr;
        bonus = std::min(acceleration_pct * bonus_per_pct, max_bonus);
    }

    // Clamp final score to a maximum of 100.0
    return std::min(base_score + bonus, 100.0);
}



double score_dividend_yield(double value) {
    return score_logarithmic(value, 6.0);
}

double score_buyback_yield(double value) {
    return score_linear(value, -5.0, 5.0);
}


ScreenerScore calculate_component_scores(const ScreenerData& data) {

    ScreenerScore score{};

    score.ticker = data.ticker;

    score.scr_debt_to_equity = score_debt_to_equity(data.debt_to_equity);
    score.scr_solvency = score_solvency(data.solvency_score);
    score.scr_current_ratio = score_current_ratio(data.current_ratio);
    score.scr_profitability = score_profitability(data.profitability_score);
    score.scr_roe = score_roe(data.roe);
    score.scr_roic = score_roic(data.roic);
    score.scr_net_margin = score_net_margin(data.net_margin_current);
    score.scr_fcf_margin = score_fcf_margin(data.fcf_margin);
    score.scr_mispricing = score_mispricing(data.mispricing);
    score.scr_eps_growth = score_eps_growth(data.eps_diluted_1yr, data.eps_diluted_3yr);
    score.scr_dividend_yield = score_dividend_yield(data.dividend_yield);
    score.scr_buyback_yield = score_buyback_yield(data.share_buyback_yield);
    score.scr_economic_moat = score_economic_moat(data.economic_moat);

    score.scoring_algoritm_low_div =
        std::numeric_limits<double>::quiet_NaN();

    score.scoring_algoritm_high_div =
        std::numeric_limits<double>::quiet_NaN();
    score.scoring_algoritm_low_div = scoring_algoritm_low_div(score);
    score.scoring_algoritm_high_div = scoring_algoritm_high_div(score);
    score.scoring_algoritm_high_div = scoring_algoritm_high_div(score);

    return score;
}


double calculate_weighted_score(
    const ScreenerScore& score,
    const std::vector<double>& weights) {

    std::vector<double> components = {
        score.scr_debt_to_equity,
        score.scr_solvency,
        score.scr_current_ratio,
        score.scr_profitability,
        score.scr_roe,
        score.scr_roic,
        score.scr_net_margin,
        score.scr_fcf_margin,
        score.scr_mispricing,
        score.scr_eps_growth,
        score.scr_dividend_yield,
        score.scr_buyback_yield,
        score.scr_economic_moat
    };

    if (weights.size() != components.size()) {
        throw std::invalid_argument(
            "Weight count does not match component count. weights=" +
            std::to_string(weights.size()) + ", components=" +
            std::to_string(components.size()));
    }

    double weighted_total = 0.0;
    double available_weight = 0.0;

    for (size_t i = 0; i < components.size(); ++i) {

        if (std::isnan(components[i])) {
            components[i] = 0.0;
        }

        weighted_total += components[i] * weights[i];
        available_weight += weights[i];
    }

    if (available_weight == 0.0) {
        return std::numeric_limits<double>::quiet_NaN();
    }

    return weighted_total / available_weight;
}


double scoring_algoritm_low_div(const ScreenerScore& score) {
    return calculate_weighted_score(score, get_scoring_weights().low_div);
}


double scoring_algoritm_high_div(const ScreenerScore& score) {
    return calculate_weighted_score(score, get_scoring_weights().high_div);
}


double score_economic_moat(const std::string& value) {
    if (value == "Wide") return 100.0;
    if (value == "Narrow") return 60.0;
    return 0.0;
}


std::string market_cap_to_string(double value) {
    // how do i round to 2 significant digits?
    double truncated_value = 0.0;
    char suffix = '\0';
    std::string result;
    
    if (value >= 1e12) {
        truncated_value = value / 1e12;
        suffix = 'T';
    } else if (value >= 1e9) {
        truncated_value = value / 1e9;
        suffix = 'B';
    } else if (value >= 1e6) {
        truncated_value = value / 1e6;
        suffix = 'M';
    }

    // Use a temp output string stream (oss) to round result and add suffix
    std::ostringstream oss;
    oss << std::fixed << std::setprecision(1) << truncated_value << suffix;
    return oss.str();
}
