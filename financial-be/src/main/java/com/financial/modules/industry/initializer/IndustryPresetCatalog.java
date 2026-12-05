package com.financial.modules.industry.initializer;

import com.financial.modules.financialindicator.enums.EvaluationDirection;
import com.financial.modules.financialindicator.enums.FinancialUnit;

import java.math.BigDecimal;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Danh mục chuẩn tham chiếu 7 nhóm ngành kinh doanh phổ biến tại Việt Nam
 * kèm bộ ngưỡng đánh giá 14 tỷ số tài chính phục vụ thẩm định tín dụng.
 */
public final class IndustryPresetCatalog {

        public static final String DEFAULT_GROUP_CODE = "GENERAL";

        private IndustryPresetCatalog() {
        }

        public record GroupPreset(
                        String code,
                        String name,
                        String description,
                        List<ThresholdPreset> thresholds) {
        }

        public record ThresholdPreset(
                        String ratioCode,
                        EvaluationDirection direction,
                        BigDecimal safeThreshold,
                        BigDecimal warningThreshold,
                        BigDecimal industryBenchmark,
                        FinancialUnit unit,
                        boolean isKeyRatio) {
        }

        public static List<GroupPreset> getStandardPresets() {
                return List.of(
                                buildGeneralPreset(),
                                buildManufacturingPreset(),
                                buildTradingRetailPreset(),
                                buildConstructionRealEstatePreset(),
                                buildLogisticsServicePreset(),
                                buildTechTelecomPreset(),
                                buildAgriculturePreset());
        }

        public static Map<String, ThresholdPreset> getPresetMapForGroup(String groupCode) {
                String targetCode = groupCode != null ? groupCode.trim().toUpperCase() : DEFAULT_GROUP_CODE;
                GroupPreset found = getStandardPresets().stream()
                                .filter(g -> g.code().equalsIgnoreCase(targetCode))
                                .findFirst()
                                .orElseGet(IndustryPresetCatalog::buildGeneralPreset);

                Map<String, ThresholdPreset> map = new LinkedHashMap<>();
                for (ThresholdPreset tp : found.thresholds()) {
                        map.put(tp.ratioCode(), tp);
                }
                return map;
        }

        // 1. GENERAL - Đa ngành / Chuẩn tham chiếu chung TT200
        private static GroupPreset buildGeneralPreset() {
                return new GroupPreset(
                                "GENERAL",
                                "Đa ngành / Chuẩn tham chiếu chung",
                                "Bộ ngưỡng chuẩn cơ sở áp dụng cho doanh nghiệp đa ngành hoặc chưa phân nhóm đặc thù",
                                List.of(
                                                tp("CURRENT_RATIO", EvaluationDirection.HIGHER_IS_BETTER, "1.50",
                                                                "1.00", "1.50", FinancialUnit.TIMES, true),
                                                tp("QUICK_RATIO", EvaluationDirection.HIGHER_IS_BETTER, "1.00", "0.70",
                                                                "1.00", FinancialUnit.TIMES, true),
                                                tp("CASH_RATIO", EvaluationDirection.HIGHER_IS_BETTER, "0.50", "0.20",
                                                                "0.50", FinancialUnit.TIMES, false),
                                                tp("DEBT_TO_EQUITY", EvaluationDirection.LOWER_IS_BETTER, "1.00",
                                                                "1.50", "1.00", FinancialUnit.TIMES, true),
                                                tp("DEBT_RATIO", EvaluationDirection.LOWER_IS_BETTER, "50.00", "65.00",
                                                                "50.00", FinancialUnit.PERCENT, true),
                                                tp("EQUITY_RATIO", EvaluationDirection.HIGHER_IS_BETTER, "40.00",
                                                                "25.00", "40.00", FinancialUnit.PERCENT, false),
                                                tp("ROA", EvaluationDirection.HIGHER_IS_BETTER, "5.00", "2.50", "5.00",
                                                                FinancialUnit.PERCENT, true),
                                                tp("ROE", EvaluationDirection.HIGHER_IS_BETTER, "12.00", "8.00",
                                                                "12.00", FinancialUnit.PERCENT, true),
                                                tp("NET_PROFIT_MARGIN", EvaluationDirection.HIGHER_IS_BETTER, "8.00",
                                                                "4.00", "8.00", FinancialUnit.PERCENT, false),
                                                tp("GROSS_PROFIT_MARGIN", EvaluationDirection.HIGHER_IS_BETTER, "20.00",
                                                                "12.00", "20.00", FinancialUnit.PERCENT, false),
                                                tp("ASSET_TURNOVER", EvaluationDirection.HIGHER_IS_BETTER, "1.20",
                                                                "0.80", "1.20", FinancialUnit.TIMES, true),
                                                tp("INVENTORY_TURNOVER", EvaluationDirection.HIGHER_IS_BETTER, "4.00",
                                                                "2.50", "4.00", FinancialUnit.TIMES, true),
                                                tp("RECEIVABLES_TURNOVER", EvaluationDirection.HIGHER_IS_BETTER, "6.00",
                                                                "3.50", "6.00", FinancialUnit.TIMES, false),
                                                tp("PAYABLES_TURNOVER", EvaluationDirection.HIGHER_IS_BETTER, "4.00",
                                                                "2.50", "4.00", FinancialUnit.TIMES, false)));
        }

        // 2. MANUFACTURING - Sản xuất công nghiệp & Chế biến
        private static GroupPreset buildManufacturingPreset() {
                return new GroupPreset(
                                "MANUFACTURING",
                                "Sản xuất công nghiệp & Chế biến",
                                "Thâm dụng tài sản cố định và nguyên vật liệu tồn kho; đòn bẩy trung bình, biên lợi nhuận gộp ổn định",
                                List.of(
                                                tp("CURRENT_RATIO", EvaluationDirection.HIGHER_IS_BETTER, "1.50",
                                                                "1.10", "1.45", FinancialUnit.TIMES, true),
                                                tp("QUICK_RATIO", EvaluationDirection.HIGHER_IS_BETTER, "0.90", "0.60",
                                                                "0.85", FinancialUnit.TIMES, true),
                                                tp("CASH_RATIO", EvaluationDirection.HIGHER_IS_BETTER, "0.35", "0.15",
                                                                "0.30", FinancialUnit.TIMES, false),
                                                tp("DEBT_TO_EQUITY", EvaluationDirection.LOWER_IS_BETTER, "1.20",
                                                                "1.80", "1.25", FinancialUnit.TIMES, true),
                                                tp("DEBT_RATIO", EvaluationDirection.LOWER_IS_BETTER, "55.00", "68.00",
                                                                "55.00", FinancialUnit.PERCENT, true),
                                                tp("EQUITY_RATIO", EvaluationDirection.HIGHER_IS_BETTER, "40.00",
                                                                "30.00", "42.00", FinancialUnit.PERCENT, false),
                                                tp("ROA", EvaluationDirection.HIGHER_IS_BETTER, "6.00", "3.00", "5.80",
                                                                FinancialUnit.PERCENT, true),
                                                tp("ROE", EvaluationDirection.HIGHER_IS_BETTER, "13.00", "8.50",
                                                                "12.50", FinancialUnit.PERCENT, true),
                                                tp("NET_PROFIT_MARGIN", EvaluationDirection.HIGHER_IS_BETTER, "7.50",
                                                                "4.00", "7.00", FinancialUnit.PERCENT, false),
                                                tp("GROSS_PROFIT_MARGIN", EvaluationDirection.HIGHER_IS_BETTER, "22.00",
                                                                "14.00", "20.00", FinancialUnit.PERCENT, false),
                                                tp("ASSET_TURNOVER", EvaluationDirection.HIGHER_IS_BETTER, "1.10",
                                                                "0.75", "1.05", FinancialUnit.TIMES, true),
                                                tp("INVENTORY_TURNOVER", EvaluationDirection.HIGHER_IS_BETTER, "4.50",
                                                                "2.80", "4.20", FinancialUnit.TIMES, true),
                                                tp("RECEIVABLES_TURNOVER", EvaluationDirection.HIGHER_IS_BETTER, "5.50",
                                                                "3.50", "5.20", FinancialUnit.TIMES, false),
                                                tp("PAYABLES_TURNOVER", EvaluationDirection.HIGHER_IS_BETTER, "4.50",
                                                                "2.80", "4.30", FinancialUnit.TIMES, false)));
        }

        // 3. TRADING_RETAIL - Thương mại, Phân phối & Bán lẻ
        private static GroupPreset buildTradingRetailPreset() {
                return new GroupPreset(
                                "TRADING_RETAIL",
                                "Thương mại, Phân phối & Bán lẻ",
                                "Vòng quay hàng hóa và tài sản nhanh, biên lợi nhuận ròng mỏng, tỷ trọng hàng tồn kho lưu động cao",
                                List.of(
                                                tp("CURRENT_RATIO", EvaluationDirection.HIGHER_IS_BETTER, "1.30",
                                                                "1.00", "1.25", FinancialUnit.TIMES, true),
                                                tp("QUICK_RATIO", EvaluationDirection.HIGHER_IS_BETTER, "0.65", "0.40",
                                                                "0.60", FinancialUnit.TIMES, true),
                                                tp("CASH_RATIO", EvaluationDirection.HIGHER_IS_BETTER, "0.30", "0.15",
                                                                "0.28", FinancialUnit.TIMES, false),
                                                tp("DEBT_TO_EQUITY", EvaluationDirection.LOWER_IS_BETTER, "1.50",
                                                                "2.20", "1.50", FinancialUnit.TIMES, true),
                                                tp("DEBT_RATIO", EvaluationDirection.LOWER_IS_BETTER, "60.00", "72.00",
                                                                "60.00", FinancialUnit.PERCENT, true),
                                                tp("EQUITY_RATIO", EvaluationDirection.HIGHER_IS_BETTER, "35.00",
                                                                "25.00", "38.00", FinancialUnit.PERCENT, false),
                                                tp("ROA", EvaluationDirection.HIGHER_IS_BETTER, "5.00", "2.50", "4.80",
                                                                FinancialUnit.PERCENT, true),
                                                tp("ROE", EvaluationDirection.HIGHER_IS_BETTER, "14.00", "9.00",
                                                                "13.50", FinancialUnit.PERCENT, true),
                                                tp("NET_PROFIT_MARGIN", EvaluationDirection.HIGHER_IS_BETTER, "4.00",
                                                                "2.00", "3.80", FinancialUnit.PERCENT, false),
                                                tp("GROSS_PROFIT_MARGIN", EvaluationDirection.HIGHER_IS_BETTER, "15.00",
                                                                "9.00", "14.50", FinancialUnit.PERCENT, false),
                                                tp("ASSET_TURNOVER", EvaluationDirection.HIGHER_IS_BETTER, "1.80",
                                                                "1.20", "1.75", FinancialUnit.TIMES, true),
                                                tp("INVENTORY_TURNOVER", EvaluationDirection.HIGHER_IS_BETTER, "6.50",
                                                                "4.00", "6.20", FinancialUnit.TIMES, true),
                                                tp("RECEIVABLES_TURNOVER", EvaluationDirection.HIGHER_IS_BETTER, "8.00",
                                                                "5.00", "7.50", FinancialUnit.TIMES, false),
                                                tp("PAYABLES_TURNOVER", EvaluationDirection.HIGHER_IS_BETTER, "6.00",
                                                                "3.80", "5.80", FinancialUnit.TIMES, false)));
        }

        // 4. CONSTRUCTION_REAL_ESTATE - Xây dựng & Bất động sản
        private static GroupPreset buildConstructionRealEstatePreset() {
                return new GroupPreset(
                                "CONSTRUCTION_REAL_ESTATE",
                                "Xây dựng & Bất động sản",
                                "Chu kỳ dự án dài hạn, sử dụng đòn bẩy nợ vay cao, tốc độ luân chuyển tài sản và tồn kho chậm",
                                List.of(
                                                tp("CURRENT_RATIO", EvaluationDirection.HIGHER_IS_BETTER, "1.35",
                                                                "1.00", "1.30", FinancialUnit.TIMES, true),
                                                tp("QUICK_RATIO", EvaluationDirection.HIGHER_IS_BETTER, "0.70", "0.45",
                                                                "0.65", FinancialUnit.TIMES, true),
                                                tp("CASH_RATIO", EvaluationDirection.HIGHER_IS_BETTER, "0.30", "0.12",
                                                                "0.25", FinancialUnit.TIMES, false),
                                                tp("DEBT_TO_EQUITY", EvaluationDirection.LOWER_IS_BETTER, "1.80",
                                                                "2.50", "1.80", FinancialUnit.TIMES, true),
                                                tp("DEBT_RATIO", EvaluationDirection.LOWER_IS_BETTER, "65.00", "75.00",
                                                                "64.00", FinancialUnit.PERCENT, true),
                                                tp("EQUITY_RATIO", EvaluationDirection.HIGHER_IS_BETTER, "32.00",
                                                                "22.00", "35.00", FinancialUnit.PERCENT, false),
                                                tp("ROA", EvaluationDirection.HIGHER_IS_BETTER, "4.00", "2.00", "3.80",
                                                                FinancialUnit.PERCENT, true),
                                                tp("ROE", EvaluationDirection.HIGHER_IS_BETTER, "11.00", "7.00",
                                                                "10.50", FinancialUnit.PERCENT, true),
                                                tp("NET_PROFIT_MARGIN", EvaluationDirection.HIGHER_IS_BETTER, "9.00",
                                                                "4.50", "8.50", FinancialUnit.PERCENT, false),
                                                tp("GROSS_PROFIT_MARGIN", EvaluationDirection.HIGHER_IS_BETTER, "22.00",
                                                                "13.00", "20.00", FinancialUnit.PERCENT, false),
                                                tp("ASSET_TURNOVER", EvaluationDirection.HIGHER_IS_BETTER, "0.60",
                                                                "0.35", "0.55", FinancialUnit.TIMES, true),
                                                tp("INVENTORY_TURNOVER", EvaluationDirection.HIGHER_IS_BETTER, "2.00",
                                                                "1.00", "1.80", FinancialUnit.TIMES, true),
                                                tp("RECEIVABLES_TURNOVER", EvaluationDirection.HIGHER_IS_BETTER, "3.50",
                                                                "2.00", "3.20", FinancialUnit.TIMES, false),
                                                tp("PAYABLES_TURNOVER", EvaluationDirection.HIGHER_IS_BETTER, "3.00",
                                                                "1.80", "2.80", FinancialUnit.TIMES, false)));
        }

        // 5. LOGISTICS_SERVICE - Dịch vụ, Vận tải & Logistics
        private static GroupPreset buildLogisticsServicePreset() {
                return new GroupPreset(
                                "LOGISTICS_SERVICE",
                                "Dịch vụ, Vận tải & Logistics",
                                "Tỷ trọng hàng tồn kho thấp, dòng tiền thu hồi nhanh, đầu tư phương tiện vận tải và hạ tầng kho bãi",
                                List.of(
                                                tp("CURRENT_RATIO", EvaluationDirection.HIGHER_IS_BETTER, "1.40",
                                                                "1.05", "1.35", FinancialUnit.TIMES, true),
                                                tp("QUICK_RATIO", EvaluationDirection.HIGHER_IS_BETTER, "1.15", "0.80",
                                                                "1.10", FinancialUnit.TIMES, true),
                                                tp("CASH_RATIO", EvaluationDirection.HIGHER_IS_BETTER, "0.45", "0.20",
                                                                "0.40", FinancialUnit.TIMES, false),
                                                tp("DEBT_TO_EQUITY", EvaluationDirection.LOWER_IS_BETTER, "1.20",
                                                                "1.80", "1.20", FinancialUnit.TIMES, true),
                                                tp("DEBT_RATIO", EvaluationDirection.LOWER_IS_BETTER, "55.00", "68.00",
                                                                "54.00", FinancialUnit.PERCENT, true),
                                                tp("EQUITY_RATIO", EvaluationDirection.HIGHER_IS_BETTER, "42.00",
                                                                "30.00", "44.00", FinancialUnit.PERCENT, false),
                                                tp("ROA", EvaluationDirection.HIGHER_IS_BETTER, "6.50", "3.50", "6.20",
                                                                FinancialUnit.PERCENT, true),
                                                tp("ROE", EvaluationDirection.HIGHER_IS_BETTER, "13.50", "9.00",
                                                                "13.00", FinancialUnit.PERCENT, true),
                                                tp("NET_PROFIT_MARGIN", EvaluationDirection.HIGHER_IS_BETTER, "8.50",
                                                                "4.50", "8.00", FinancialUnit.PERCENT, false),
                                                tp("GROSS_PROFIT_MARGIN", EvaluationDirection.HIGHER_IS_BETTER, "24.00",
                                                                "15.00", "22.50", FinancialUnit.PERCENT, false),
                                                tp("ASSET_TURNOVER", EvaluationDirection.HIGHER_IS_BETTER, "1.25",
                                                                "0.85", "1.20", FinancialUnit.TIMES, true),
                                                tp("INVENTORY_TURNOVER", EvaluationDirection.HIGHER_IS_BETTER, "8.00",
                                                                "4.50", "7.50", FinancialUnit.TIMES, true),
                                                tp("RECEIVABLES_TURNOVER", EvaluationDirection.HIGHER_IS_BETTER, "6.50",
                                                                "4.00", "6.20", FinancialUnit.TIMES, false),
                                                tp("PAYABLES_TURNOVER", EvaluationDirection.HIGHER_IS_BETTER, "5.50",
                                                                "3.20", "5.00", FinancialUnit.TIMES, false)));
        }

        // 6. TECH_TELECOM - Công nghệ thông tin & Viễn thông
        private static GroupPreset buildTechTelecomPreset() {
                return new GroupPreset(
                                "TECH_TELECOM",
                                "Công nghệ thông tin & Viễn thông",
                                "Biên lợi nhuận gộp và ROE cao, cấu trúc vốn ít vay nợ, thanh khoản tiền mặt dồi dào",
                                List.of(
                                                tp("CURRENT_RATIO", EvaluationDirection.HIGHER_IS_BETTER, "1.80",
                                                                "1.25", "1.75", FinancialUnit.TIMES, true),
                                                tp("QUICK_RATIO", EvaluationDirection.HIGHER_IS_BETTER, "1.50", "1.00",
                                                                "1.45", FinancialUnit.TIMES, true),
                                                tp("CASH_RATIO", EvaluationDirection.HIGHER_IS_BETTER, "0.70", "0.35",
                                                                "0.65", FinancialUnit.TIMES, false),
                                                tp("DEBT_TO_EQUITY", EvaluationDirection.LOWER_IS_BETTER, "0.80",
                                                                "1.30", "0.75", FinancialUnit.TIMES, true),
                                                tp("DEBT_RATIO", EvaluationDirection.LOWER_IS_BETTER, "45.00", "60.00",
                                                                "42.00", FinancialUnit.PERCENT, true),
                                                tp("EQUITY_RATIO", EvaluationDirection.HIGHER_IS_BETTER, "50.00",
                                                                "35.00", "55.00", FinancialUnit.PERCENT, false),
                                                tp("ROA", EvaluationDirection.HIGHER_IS_BETTER, "9.00", "5.00", "8.80",
                                                                FinancialUnit.PERCENT, true),
                                                tp("ROE", EvaluationDirection.HIGHER_IS_BETTER, "16.00", "10.50",
                                                                "15.50", FinancialUnit.PERCENT, true),
                                                tp("NET_PROFIT_MARGIN", EvaluationDirection.HIGHER_IS_BETTER, "12.00",
                                                                "6.50", "11.50", FinancialUnit.PERCENT, false),
                                                tp("GROSS_PROFIT_MARGIN", EvaluationDirection.HIGHER_IS_BETTER, "35.00",
                                                                "22.00", "34.00", FinancialUnit.PERCENT, false),
                                                tp("ASSET_TURNOVER", EvaluationDirection.HIGHER_IS_BETTER, "1.15",
                                                                "0.80", "1.10", FinancialUnit.TIMES, true),
                                                tp("INVENTORY_TURNOVER", EvaluationDirection.HIGHER_IS_BETTER, "7.00",
                                                                "4.00", "6.50", FinancialUnit.TIMES, true),
                                                tp("RECEIVABLES_TURNOVER", EvaluationDirection.HIGHER_IS_BETTER, "5.50",
                                                                "3.50", "5.30", FinancialUnit.TIMES, false),
                                                tp("PAYABLES_TURNOVER", EvaluationDirection.HIGHER_IS_BETTER, "5.00",
                                                                "3.00", "4.80", FinancialUnit.TIMES, false)));
        }

        // 7. AGRICULTURE_AQUACULTURE - Nông - Lâm - Thủy sản
        private static GroupPreset buildAgriculturePreset() {
                return new GroupPreset(
                                "AGRICULTURE_AQUACULTURE",
                                "Nông - Lâm - Thủy sản",
                                "Chu kỳ sinh học & mùa vụ rõ rệt, tồn kho sinh vật/nông sản cao, cần đệm thanh khoản an toàn",
                                List.of(
                                                tp("CURRENT_RATIO", EvaluationDirection.HIGHER_IS_BETTER, "1.50",
                                                                "1.10", "1.45", FinancialUnit.TIMES, true),
                                                tp("QUICK_RATIO", EvaluationDirection.HIGHER_IS_BETTER, "0.80", "0.50",
                                                                "0.75", FinancialUnit.TIMES, true),
                                                tp("CASH_RATIO", EvaluationDirection.HIGHER_IS_BETTER, "0.35", "0.15",
                                                                "0.30", FinancialUnit.TIMES, false),
                                                tp("DEBT_TO_EQUITY", EvaluationDirection.LOWER_IS_BETTER, "1.10",
                                                                "1.65", "1.10", FinancialUnit.TIMES, true),
                                                tp("DEBT_RATIO", EvaluationDirection.LOWER_IS_BETTER, "52.00", "65.00",
                                                                "52.00", FinancialUnit.PERCENT, true),
                                                tp("EQUITY_RATIO", EvaluationDirection.HIGHER_IS_BETTER, "45.00",
                                                                "32.00", "46.00", FinancialUnit.PERCENT, false),
                                                tp("ROA", EvaluationDirection.HIGHER_IS_BETTER, "5.00", "2.50", "4.80",
                                                                FinancialUnit.PERCENT, true),
                                                tp("ROE", EvaluationDirection.HIGHER_IS_BETTER, "11.50", "7.50",
                                                                "11.00", FinancialUnit.PERCENT, true),
                                                tp("NET_PROFIT_MARGIN", EvaluationDirection.HIGHER_IS_BETTER, "6.50",
                                                                "3.00", "6.00", FinancialUnit.PERCENT, false),
                                                tp("GROSS_PROFIT_MARGIN", EvaluationDirection.HIGHER_IS_BETTER, "18.00",
                                                                "11.00", "17.50", FinancialUnit.PERCENT, false),
                                                tp("ASSET_TURNOVER", EvaluationDirection.HIGHER_IS_BETTER, "1.10",
                                                                "0.75", "1.05", FinancialUnit.TIMES, true),
                                                tp("INVENTORY_TURNOVER", EvaluationDirection.HIGHER_IS_BETTER, "3.50",
                                                                "2.00", "3.40", FinancialUnit.TIMES, true),
                                                tp("RECEIVABLES_TURNOVER", EvaluationDirection.HIGHER_IS_BETTER, "6.00",
                                                                "3.50", "5.80", FinancialUnit.TIMES, false),
                                                tp("PAYABLES_TURNOVER", EvaluationDirection.HIGHER_IS_BETTER, "4.50",
                                                                "2.50", "4.20", FinancialUnit.TIMES, false)));
        }

        private static ThresholdPreset tp(
                        String ratioCode,
                        EvaluationDirection direction,
                        String safe,
                        String warning,
                        String benchmark,
                        FinancialUnit unit,
                        boolean isKeyRatio) {
                return new ThresholdPreset(
                                ratioCode,
                                direction,
                                new BigDecimal(safe),
                                new BigDecimal(warning),
                                new BigDecimal(benchmark),
                                unit,
                                isKeyRatio);
        }
}
