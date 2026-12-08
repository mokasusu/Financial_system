package com.financial.modules.billing.payment;

import com.financial.modules.billing.entity.PaymentOrder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.Map;
import java.util.TreeMap;

/**
 * Simulated VNPay QR gateway.
 * Generates a VNPay-style HMAC-SHA512 signed payload and a VietQR image URL pointing to the configured
 * bank account (default: MBBank 0376209131 - NGUYEN VIET SU). No real money is collected.
 */
@Component
public class MockVnPayGateway implements PaymentGateway {

    private static final DateTimeFormatter VNP_TIME = DateTimeFormatter.ofPattern("yyyyMMddHHmmss");

    private final boolean mockEnabled;
    private final String tmnCode;
    private final String hashSecret;
    private final String returnUrl;
    private final String bankCode;
    private final String bankAccountNo;
    private final String bankAccountName;

    public MockVnPayGateway(
            @Value("${app.payment.mock:true}") boolean mockEnabled,
            @Value("${app.payment.vnpay.tmn-code:MOCKVNPAY}") String tmnCode,
            @Value("${app.payment.vnpay.hash-secret:MOCK_VNPAY_SECRET_KEY_CHANGE_IN_PROD}") String hashSecret,
            @Value("${app.payment.vnpay.return-url:http://localhost:3000/billing}") String returnUrl,
            @Value("${app.payment.bank.code:MB}") String bankCode,
            @Value("${app.payment.bank.account-no:0376209131}") String bankAccountNo,
            @Value("${app.payment.bank.account-name:NGUYEN VIET SU}") String bankAccountName) {
        this.mockEnabled = mockEnabled;
        this.tmnCode = tmnCode;
        this.hashSecret = hashSecret;
        this.returnUrl = returnUrl;
        this.bankCode = bankCode;
        this.bankAccountNo = bankAccountNo;
        this.bankAccountName = bankAccountName;
    }

    @Override
    public String providerName() {
        return "VNPAY";
    }

    @Override
    public boolean isMock() {
        return mockEnabled;
    }

    @Override
    public QrCheckoutData createQrCheckout(PaymentOrder order) {
        long vnpAmount = order.getAmount().longValue() * 100L;
        String createDate = LocalDateTime.now().format(VNP_TIME);
        String expireDate = order.getExpiresAt().format(VNP_TIME);

        TreeMap<String, String> params = new TreeMap<>();
        params.put("vnp_Version", "2.1.0");
        params.put("vnp_Command", "pay");
        params.put("vnp_TmnCode", tmnCode);
        params.put("vnp_Amount", String.valueOf(vnpAmount));
        params.put("vnp_CurrCode", "VND");
        params.put("vnp_TxnRef", order.getTxnRef());
        params.put("vnp_OrderInfo", "Thanh toan " + order.getItemCode() + " " + order.getTxnRef());
        params.put("vnp_OrderType", "other");
        params.put("vnp_Locale", "vn");
        params.put("vnp_ReturnUrl", returnUrl);
        params.put("vnp_CreateDate", createDate);
        params.put("vnp_ExpireDate", expireDate);

        String query = buildQuery(params);
        String hash = hmacSha512(hashSecret, query);
        String qrPayload = "https://sandbox.vnpayment.vn/paymentv2/vpcpay.html?" + query + "&vnp_SecureHash=" + hash;

        String addInfo = urlEncode(order.getTxnRef());
        String encodedName = urlEncode(bankAccountName);
        String qrImageUrl = String.format(
                "https://img.vietqr.io/image/%s-%s-compact2.png?amount=%d&addInfo=%s&accountName=%s",
                urlEncode(bankCode),
                urlEncode(bankAccountNo),
                order.getAmount().longValue(),
                addInfo,
                encodedName
        );

        return new QrCheckoutData(qrPayload, qrImageUrl, bankCode, bankAccountNo, bankAccountName);
    }

    @Override
    public Map<String, String> buildMockIpnParams(PaymentOrder order, boolean success) {
        TreeMap<String, String> params = new TreeMap<>();
        params.put("vnp_TmnCode", tmnCode);
        params.put("vnp_Amount", String.valueOf(order.getAmount().longValue() * 100L));
        params.put("vnp_BankCode", bankCode);
        params.put("vnp_OrderInfo", "Thanh toan " + order.getItemCode() + " " + order.getTxnRef());
        params.put("vnp_PayDate", LocalDateTime.now().format(VNP_TIME));
        params.put("vnp_ResponseCode", success ? "00" : "24");
        params.put("vnp_TransactionStatus", success ? "00" : "02");
        params.put("vnp_TransactionNo", "MOCK" + System.currentTimeMillis());
        params.put("vnp_TxnRef", order.getTxnRef());

        String hash = hmacSha512(hashSecret, buildQuery(params));
        params.put("vnp_SecureHash", hash);
        return params;
    }

    @Override
    public boolean verifyIpnSignature(Map<String, String> params) {
        if (params == null) {
            return false;
        }
        String receivedHash = params.get("vnp_SecureHash");
        if (receivedHash == null || receivedHash.isBlank()) {
            return false;
        }
        TreeMap<String, String> sorted = new TreeMap<>();
        for (Map.Entry<String, String> entry : params.entrySet()) {
            String key = entry.getKey();
            String value = entry.getValue();
            if (value == null || value.isBlank()) {
                continue;
            }
            if ("vnp_SecureHash".equals(key) || "vnp_SecureHashType".equals(key)) {
                continue;
            }
            sorted.put(key, value);
        }
        String expectedHash = hmacSha512(hashSecret, buildQuery(sorted));
        return MessageDigest.isEqual(
                expectedHash.toLowerCase().getBytes(StandardCharsets.UTF_8),
                receivedHash.trim().toLowerCase().getBytes(StandardCharsets.UTF_8)
        );
    }

    private static String buildQuery(TreeMap<String, String> sorted) {
        StringBuilder sb = new StringBuilder();
        for (Map.Entry<String, String> entry : sorted.entrySet()) {
            if (sb.length() > 0) {
                sb.append('&');
            }
            sb.append(urlEncode(entry.getKey())).append('=').append(urlEncode(entry.getValue()));
        }
        return sb.toString();
    }

    private static String urlEncode(String s) {
        return URLEncoder.encode(s, StandardCharsets.UTF_8);
    }

    public static String hmacSha512(String key, String data) {
        try {
            Mac hmac = Mac.getInstance("HmacSHA512");
            SecretKeySpec secretKey = new SecretKeySpec(key.getBytes(StandardCharsets.UTF_8), "HmacSHA512");
            hmac.init(secretKey);
            byte[] bytes = hmac.doFinal(data.getBytes(StandardCharsets.UTF_8));
            StringBuilder hex = new StringBuilder(bytes.length * 2);
            for (byte b : bytes) {
                hex.append(String.format("%02x", b));
            }
            return hex.toString();
        } catch (Exception e) {
            throw new IllegalStateException("Unable to compute HMAC-SHA512", e);
        }
    }
}