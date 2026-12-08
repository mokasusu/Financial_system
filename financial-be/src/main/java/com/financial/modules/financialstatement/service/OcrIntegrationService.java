package com.financial.modules.financialstatement.service;

import com.financial.modules.billing.enums.UsageFeature;
import com.financial.modules.billing.service.EntitlementService;
import com.financial.common.config.AsyncConfig;
import com.financial.common.exception.OcrApiException;
import com.financial.common.exception.OcrTimeoutException;
import com.financial.common.storage.SupabaseStorageService;
import com.financial.modules.financialstatement.client.OcrApiClient;
import com.financial.modules.financialstatement.entity.FinancialStatement;
import com.financial.modules.financialstatement.entity.FinancialStatementItem;
import com.financial.modules.financialstatement.enums.FinancialStatementStatus;
import com.financial.modules.financialstatement.enums.MappingStatus;
import com.financial.modules.financialstatement.repository.FinancialStatementItemRepository;
import com.financial.modules.financialstatement.repository.FinancialStatementRepository;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.io.File;
import java.nio.file.Files;
import java.time.LocalDateTime;
import java.util.List;

@Service
public class OcrIntegrationService {

    private static final Logger log = LoggerFactory.getLogger(OcrIntegrationService.class);

    private final FinancialStatementRepository statementRepository;
    private final FinancialStatementItemRepository itemRepository;
    private final OcrApiClient ocrApiClient;
    private final FinancialIndicatorMappingService mappingService;
    private final SupabaseStorageService supabaseStorageService;

    @Autowired(required = false)
    private EntitlementService entitlementService;

    public OcrIntegrationService(
            FinancialStatementRepository statementRepository,
            FinancialStatementItemRepository itemRepository,
            OcrApiClient ocrApiClient,
            FinancialIndicatorMappingService mappingService) {
        this(statementRepository, itemRepository, ocrApiClient, mappingService, null);
    }

    @Autowired
    public OcrIntegrationService(
            FinancialStatementRepository statementRepository,
            FinancialStatementItemRepository itemRepository,
            OcrApiClient ocrApiClient,
            FinancialIndicatorMappingService mappingService,
            SupabaseStorageService supabaseStorageService) {
        this.statementRepository = statementRepository;
        this.itemRepository = itemRepository;
        this.ocrApiClient = ocrApiClient;
        this.mappingService = mappingService;
        this.supabaseStorageService = supabaseStorageService;
    }

    @Async(AsyncConfig.OCR_TASK_EXECUTOR)
    public void processFinancialStatementAsync(Long statementId) {
        executeOcrJob(statementId, null, false);
    }

    @Async(AsyncConfig.OCR_TASK_EXECUTOR)
    public void processFinancialStatementAsync(Long statementId, byte[] preloadedFileBytes) {
        executeOcrJob(statementId, preloadedFileBytes, false);
    }

    @Async(AsyncConfig.OCR_TASK_EXECUTOR)
    public void processFinancialStatementAsync(Long statementId, byte[] preloadedFileBytes, boolean storeImages) {
        executeOcrJob(statementId, preloadedFileBytes, storeImages);
    }

    private FinancialStatement loadStatementWithRetry(Long statementId) {
        for (int attempt = 1; attempt <= 5; attempt++) {
            FinancialStatement statement = statementRepository.findById(statementId).orElse(null);
            if (statement != null) {
                return statement;
            }
            if (attempt < 5) {
                try {
                    Thread.sleep(200L);
                } catch (InterruptedException ie) {
                    Thread.currentThread().interrupt();
                    break;
                }
            }
        }
        return null;
    }

    private void executeOcrJob(Long statementId, byte[] preloadedFileBytes, boolean storeImages) {
        log.info("Starting background OCR job for financial statement ID: {}", statementId);

        FinancialStatement statement = loadStatementWithRetry(statementId);
        if (statement == null) {
            log.error("Statement ID {} not found for background OCR processing after retries", statementId);
            return;
        }

        if (statement.getProcessingStatus() == FinancialStatementStatus.CANCEL_REQUESTED ||
            statement.getProcessingStatus() == FinancialStatementStatus.CANCELLED) {
            log.info("Statement ID {} was cancelled before OCR processing started", statementId);
            statement.setProcessingStatus(FinancialStatementStatus.CANCELLED);
            statement.setErrorMessage("Statement processing was cancelled by user.");
            statementRepository.save(statement);
            return;
        }

        statement.setProcessingStatus(FinancialStatementStatus.PROCESSING);
        statement.setProcessingStartedAt(LocalDateTime.now());
        statementRepository.save(statement);

        try {
            byte[] fileBytes = preloadedFileBytes;
            if (fileBytes == null || fileBytes.length == 0) {
                fileBytes = loadFileBytesFromStorage(statement);
            }

            String ocrResponseJson = ocrApiClient.analyzeFinancialStatement(
                    fileBytes,
                    statement.getFileName(),
                    statement.getPeriod(),
                    false,
                    storeImages
            );

            statement = statementRepository.findById(statementId).orElse(null);
            if (statement == null) return;

            if (statement.getProcessingStatus() == FinancialStatementStatus.CANCEL_REQUESTED ||
                statement.getProcessingStatus() == FinancialStatementStatus.CANCELLED) {
                log.warn("Statement ID {} was cancelled while waiting for OCR response. Discarding results.", statementId);
                statement.setProcessingStatus(FinancialStatementStatus.CANCELLED);
                statement.setErrorMessage("Statement processing was cancelled by user.");
                statementRepository.save(statement);
                return;
            }

            List<FinancialStatementItem> existingItems = itemRepository.findByFinancialStatementId(statementId);
            if (!existingItems.isEmpty()) {
                itemRepository.deleteAll(existingItems);
                itemRepository.flush();
            }

            statement.setOriginalOcrResponse(ocrResponseJson);
            List<FinancialStatementItem> items = mappingService.mapOcrResponse(statement, ocrResponseJson);
            itemRepository.saveAll(items);

            boolean hasNeedsReview = items.stream()
                    .anyMatch(i -> i.getMappingStatus() == MappingStatus.NEEDS_REVIEW);

            statement.setProcessingStatus(hasNeedsReview
                    ? FinancialStatementStatus.REVIEWING_DATA
                    : FinancialStatementStatus.COMPLETED);
            statement.setProcessingCompletedAt(LocalDateTime.now());
            statement.setErrorCode(null);
            statement.setErrorMessage(null);

            statementRepository.save(statement);
            log.info("Successfully completed OCR processing for statement ID: {}", statementId);
            if (entitlementService != null) {
                entitlementService.commitQuietly(UsageFeature.OCR, statementId);
            }

        } catch (OcrTimeoutException ex) {
            log.error("OCR timeout encountered for statement ID {}: {}", statementId, ex.getMessage());
            updateFailureStatus(statementId, ex.getErrorCode(), ex.getMessage());
        } catch (OcrApiException ex) {
            log.error("OCR API error for statement ID {}: [{}] {}", statementId, ex.getErrorCode(), ex.getMessage());
            updateFailureStatus(statementId, ex.getErrorCode(), ex.getMessage());
        } catch (Exception ex) {
            log.error("Unexpected error during OCR processing for statement ID {}: {}", statementId, ex.getMessage(), ex);
            updateFailureStatus(statementId, "OCR_ANALYSIS_FAILED", "OCR processing failed: " + ex.getMessage());
        }
    }

    private byte[] loadFileBytesFromStorage(FinancialStatement statement) throws Exception {
        /*
        if (supabaseStorageService != null && supabaseStorageService.isEnabled()
                && statement.getSupabaseStoragePath() != null && !statement.getSupabaseStoragePath().isBlank()) {
            return supabaseStorageService.downloadFile(statement.getSupabaseStoragePath());
        }
        */
        if (statement.getFilePath() != null && !statement.getFilePath().isBlank()) {
            File file = new File(statement.getFilePath());
            if (file.exists()) {
                return Files.readAllBytes(file.toPath());
            }
        }
        throw new IllegalStateException("Uploaded file not found in Supabase or local storage for statement ID: " + statement.getId());
    }

    @Transactional
    public void updateFailureStatus(Long statementId, String errorCode, String errorMessage) {
        if (entitlementService != null) {
            entitlementService.refundQuietly(UsageFeature.OCR, statementId);
        }
        FinancialStatement statement = statementRepository.findById(statementId).orElse(null);
        if (statement != null) {
            if (statement.getProcessingStatus() != FinancialStatementStatus.CANCELLED) {
                statement.setProcessingStatus(FinancialStatementStatus.FAILED);
                statement.setErrorCode(errorCode);
                statement.setErrorMessage(errorMessage);
                statement.setProcessingCompletedAt(LocalDateTime.now());
                statementRepository.save(statement);
            }
        }
    }
}
