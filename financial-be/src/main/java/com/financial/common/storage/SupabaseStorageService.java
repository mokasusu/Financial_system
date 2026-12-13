package com.financial.common.storage;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.financial.common.config.SupabaseProperties;
import com.financial.common.exception.StorageOperationException;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Service;
import org.springframework.web.client.HttpStatusCodeException;
import org.springframework.web.client.RestClient;

import java.net.URI;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;

@Slf4j
@Service
public class SupabaseStorageService {

    private final SupabaseProperties properties;
    private final ObjectMapper objectMapper;
    private final RestClient restClient;

    public SupabaseStorageService(SupabaseProperties properties, ObjectMapper objectMapper) {
        this.properties = properties;
        this.objectMapper = objectMapper;
        SimpleClientHttpRequestFactory factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(15_000);
        factory.setReadTimeout(60_000);
        this.restClient = RestClient.builder()
                .requestFactory(factory)
                .build();
    }

    public record StoredObjectInfo(
            String bucket,
            String objectKey,
            String fullStoragePath, // format: "{bucket}/{objectKey}"
            String publicUrl
    ) {
    }

    public boolean isEnabled() {
        return properties.isConfigured();
    }

    public StoredObjectInfo uploadFile(String objectKey, byte[] fileBytes, String contentType) {
        if (!isEnabled()) {
            throw new StorageOperationException("Chưa cấu hình kết nối Supabase Storage trong tệp .env.");
        }

        String baseUrl = trimTrailingSlash(properties.getUrl());
        String targetBucket = properties.getBucket() != null && !properties.getBucket().isBlank()
                ? properties.getBucket().trim()
                : "financial-statements";
        String resolvedMime = (contentType != null && !contentType.isBlank()) ? contentType : "application/pdf";

        try {
            return executeUpload(baseUrl, targetBucket, objectKey, fileBytes, resolvedMime);
        } catch (HttpStatusCodeException ex) {
            String responseBody = ex.getResponseBodyAsString();
            if (responseBody != null && responseBody.toLowerCase().contains("bucket not found")) {
                log.warn("Supabase bucket '{}' not found. Attempting bucket discovery or creation...", targetBucket);
                String resolvedBucket = resolveOrCreateBucket(baseUrl, targetBucket);
                try {
                    return executeUpload(baseUrl, resolvedBucket, objectKey, fileBytes, resolvedMime);
                } catch (Exception retryEx) {
                    throw new StorageOperationException(
                            "Không thể lưu tệp BCTC lên Supabase bucket '" + resolvedBucket + "': " + retryEx.getMessage(),
                            retryEx
                    );
                }
            }
            throw new StorageOperationException(
                    "Lỗi tải tệp BCTC lên Supabase Storage (" + ex.getStatusCode() + "): " + responseBody,
                    ex
            );
        } catch (Exception ex) {
            throw new StorageOperationException("Không thể kết nối tới Supabase Storage: " + ex.getMessage(), ex);
        }
    }

    public byte[] downloadFile(String fullStoragePath) {
        if (!isEnabled() || fullStoragePath == null || fullStoragePath.isBlank()) {
            throw new StorageOperationException("Đường dẫn tệp trên Supabase không hợp lệ.");
        }

        String baseUrl = trimTrailingSlash(properties.getUrl());
        String[] parts = splitBucketAndKey(fullStoragePath);
        String bucket = parts[0];
        String objectKey = parts[1];
        String encodedPath = encodePathSegments(objectKey);

        // 1. Try authenticated/direct object endpoint with apikey
        String directUri = baseUrl + "/storage/v1/object/" + encodeSegment(bucket) + "/" + encodedPath;
        try {
            byte[] data = restClient.get()
                    .uri(URI.create(directUri))
                    .headers(this::applySupabaseAuthHeaders)
                    .retrieve()
                    .body(byte[].class);
            if (data != null && data.length > 0) {
                return data;
            }
        } catch (Exception ex) {
            log.debug("Direct download failed for '{}', trying public endpoint: {}", fullStoragePath, ex.getMessage());
        }

        // 2. Fallback to public object endpoint
        String publicUri = baseUrl + "/storage/v1/object/public/" + encodeSegment(bucket) + "/" + encodedPath;
        try {
            byte[] data = restClient.get()
                    .uri(URI.create(publicUri))
                    .headers(this::applySupabaseAuthHeaders)
                    .retrieve()
                    .body(byte[].class);
            if (data != null) {
                return data;
            }
            throw new StorageOperationException("Tệp BCTC trên Supabase rỗng: " + fullStoragePath);
        } catch (Exception ex) {
            throw new StorageOperationException("Không thể tải tệp BCTC từ Supabase Storage: " + ex.getMessage(), ex);
        }
    }

    public void deleteFileQuietly(String fullStoragePath) {
        if (!isEnabled() || fullStoragePath == null || fullStoragePath.isBlank()) {
            return;
        }
        try {
            String baseUrl = trimTrailingSlash(properties.getUrl());
            String[] parts = splitBucketAndKey(fullStoragePath);
            String uri = baseUrl + "/storage/v1/object/" + encodeSegment(parts[0]) + "/" + encodePathSegments(parts[1]);
            restClient.delete()
                    .uri(URI.create(uri))
                    .headers(this::applySupabaseAuthHeaders)
                    .retrieve()
                    .toBodilessEntity();
            log.info("Deleted object from Supabase Storage: {}", fullStoragePath);
        } catch (Exception ex) {
            log.warn("Could not delete object '{}' from Supabase Storage: {}", fullStoragePath, ex.getMessage());
        }
    }

    private StoredObjectInfo executeUpload(
            String baseUrl,
            String bucket,
            String objectKey,
            byte[] fileBytes,
            String contentType
    ) {
        String encodedKey = encodePathSegments(objectKey);
        String uploadUri = baseUrl + "/storage/v1/object/" + encodeSegment(bucket) + "/" + encodedKey;

        restClient.post()
                .uri(URI.create(uploadUri))
                .headers(headers -> {
                    applySupabaseAuthHeaders(headers);
                    headers.set("x-upsert", "true");
                    headers.setContentType(MediaType.parseMediaType(contentType));
                })
                .body(fileBytes)
                .retrieve()
                .toBodilessEntity();

        String publicUrl = baseUrl + "/storage/v1/object/public/" + encodeSegment(bucket) + "/" + encodedKey;
        String fullPath = bucket + "/" + objectKey;
        log.info("Uploaded financial statement to Supabase Storage: {}", fullPath);
        return new StoredObjectInfo(bucket, objectKey, fullPath, publicUrl);
    }

    private String resolveOrCreateBucket(String baseUrl, String preferredBucket) {
        try {
            String json = restClient.get()
                    .uri(URI.create(baseUrl + "/storage/v1/bucket"))
                    .headers(this::applySupabaseAuthHeaders)
                    .retrieve()
                    .body(String.class);

            if (json != null && !json.isBlank()) {
                List<Map<String, Object>> buckets = objectMapper.readValue(json, new TypeReference<>() {});
                if (!buckets.isEmpty()) {
                    for (Map<String, Object> b : buckets) {
                        String id = String.valueOf(b.get("id"));
                        if (preferredBucket.equalsIgnoreCase(id)) {
                            return id;
                        }
                    }
                    Object firstId = buckets.get(0).get("id");
                    if (firstId != null && !String.valueOf(firstId).isBlank()) {
                        log.info("Using existing Supabase bucket '{}'", firstId);
                        return String.valueOf(firstId);
                    }
                }
            }
        } catch (Exception ex) {
            log.debug("Could not list Supabase buckets: {}", ex.getMessage());
        }

        try {
            Map<String, Object> createBody = Map.of(
                    "id", preferredBucket,
                    "name", preferredBucket,
                    "public", true
            );
            restClient.post()
                    .uri(URI.create(baseUrl + "/storage/v1/bucket"))
                    .headers(headers -> {
                        applySupabaseAuthHeaders(headers);
                        headers.setContentType(MediaType.APPLICATION_JSON);
                    })
                    .body(createBody)
                    .retrieve()
                    .toBodilessEntity();
            log.info("Created new public Supabase bucket '{}'", preferredBucket);
        } catch (Exception ex) {
            log.warn("Auto-creating Supabase bucket '{}' skipped/failed: {}", preferredBucket, ex.getMessage());
        }
        return preferredBucket;
    }

    /**
     * Applies proper authentication headers for both modern opaque Supabase keys (sb_publishable_ / sb_secret_)
     * and legacy JWT keys (eyJ...).
     */
    private void applySupabaseAuthHeaders(HttpHeaders headers) {
        String key = properties.getKey().trim();
        headers.set("apikey", key);
        // Modern sb_publishable_ / sb_secret_ keys are NOT JWTs and must NOT be sent as Bearer tokens
        if (key.startsWith("eyJ")) {
            headers.setBearerAuth(key);
        }
    }

    private String[] splitBucketAndKey(String fullPath) {
        String cleaned = fullPath.startsWith("/") ? fullPath.substring(1) : fullPath;
        int idx = cleaned.indexOf('/');
        if (idx <= 0) {
            String defaultBucket = properties.getBucket() != null ? properties.getBucket() : "financial-statements";
            return new String[]{defaultBucket, cleaned};
        }
        return new String[]{cleaned.substring(0, idx), cleaned.substring(idx + 1)};
    }

    private String encodePathSegments(String path) {
        String[] segments = path.split("/");
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < segments.length; i++) {
            if (segments[i].isEmpty()) continue;
            if (sb.length() > 0) sb.append('/');
            sb.append(encodeSegment(segments[i]));
        }
        return sb.toString();
    }

    private String encodeSegment(String segment) {
        return URLEncoder.encode(segment, StandardCharsets.UTF_8).replace("+", "%20");
    }

    private String trimTrailingSlash(String url) {
        String t = url.trim();
        while (t.endsWith("/")) {
            t = t.substring(0, t.length() - 1);
        }
        return t;
    }
}
