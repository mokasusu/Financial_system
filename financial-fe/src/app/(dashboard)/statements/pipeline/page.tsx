"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import {
  UploadCloud,
  FileText,
  Loader2,
  AlertCircle,
  ArrowRight,
} from "lucide-react";
import { statementService } from "@/features/statements/services";
import { useLoanApplicationStore } from "@/stores/loan-application-store";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/card";

import { PipelineStepper } from "@/features/statements/components/pipeline-stepper";

export default function NewStatementPipelinePage() {
  const router = useRouter();
  const activeLoan = useLoanApplicationStore((state) => state.activeLoanApplication);
  const activeLoanId = useLoanApplicationStore((state) => state.activeLoanApplicationId);

  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      const file = e.target.files[0];
      if (!/\.(pdf|png|jpe?g|tiff?|bmp|webp|txt)$/i.test(file.name)) {
        setSelectedFile(null);
        e.target.value = "";
        setErrorMessage("Định dạng tệp không được hỗ trợ. Vui lòng chọn PDF, ảnh scan hoặc tệp TXT.");
        return;
      }
      if (file.size > 25 * 1024 * 1024) {
        setSelectedFile(null);
        e.target.value = "";
        setErrorMessage("Dung lượng file vượt quá giới hạn cho phép (Tối đa 25MB).");
        return;
      }
      setSelectedFile(file);
      setErrorMessage(null);
    }
  };

  const handleManualEntry = async () => {
    if (!activeLoanId) {
      setErrorMessage("Vui lòng chọn hoặc tạo Hồ sơ Yêu cầu Vay vốn trước khi nhập BCTC.");
      return;
    }
    try {
      setIsLoading(true);
      setErrorMessage(null);
      const res = await statementService.createManual(activeLoanId);
      router.push(`/statements/${res.id}/analysis?step=3`);
    } catch (err: unknown) {
      setErrorMessage(
        (err as { message?: string })?.message || "Không thể tạo báo cáo nhập thủ công."
      );
    } finally {
      setIsLoading(false);
    }
  };

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedFile) {
      setErrorMessage("Vui lòng chọn tệp Báo cáo Tài chính dạng PDF hoặc hình ảnh scan.");
      return;
    }

    if (!activeLoanId) {
      setErrorMessage("Vui lòng chọn hoặc tạo Hồ sơ Yêu cầu Vay vốn trước khi tải lên BCTC.");
      return;
    }

    try {
      setIsLoading(true);
      setErrorMessage(null);

      const res = await statementService.upload(
        selectedFile,
        "current",
        true,
        false,
        activeLoanId
      );

      // Redirect immediately to Step 2 (OCR Processing) with the created statement ID
      router.push(`/statements/${res.id}/analysis?step=2`);
    } catch (err: unknown) {
      const message =
        (err as { message?: string })?.message ||
        "Tải lên tệp BCTC thất bại. Vui lòng kiểm tra định dạng file.";
      setErrorMessage(message);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      {/* Thanh tiến trình 4 bước */}
      <PipelineStepper currentStep={1} />

      <Card className="bg-white shadow-xs">
        <CardHeader className="border-b border-slate-100 pb-3">
          <CardTitle className="text-sm font-semibold text-slate-800">
            Chọn tệp Báo cáo Tài chính (PDF / Ảnh Scan)
          </CardTitle>
          <CardDescription className="text-xs text-slate-500">
            {activeLoan ? (
              <span>
                Hồ sơ thụ hưởng:{" "}
                <strong className="text-slate-800">{activeLoan.companyName}</strong> ({activeLoan.applicationCode}) • Ngành:{" "}
                <strong className="text-[#006c49]">{activeLoan.industryGroupName}</strong>
              </span>
            ) : activeLoanId ? (
              <span>Hồ sơ đã chọn: #{activeLoanId}</span>
            ) : (
              <span>
                Chưa chọn Hồ sơ Vay vốn.{" "}
                <Link href="/loan-applications" className="text-[#006c49] font-bold underline">
                  Chọn hồ sơ vay
                </Link>
              </span>
            )}
          </CardDescription>
        </CardHeader>

        <CardContent className="p-6">
          {!activeLoanId ? (
            <div className="rounded-xl border border-amber-200 bg-amber-50 p-6 text-center">
              <p className="text-sm font-semibold text-slate-800">
                Chọn hồ sơ vay vốn trước khi tải BCTC
              </p>
              <p className="mt-1 text-xs text-slate-600">
                Mỗi báo cáo sẽ được lưu và phân tích trong hồ sơ bạn chọn.
              </p>
              <Link
                href="/loan-applications"
                className="mt-4 inline-flex h-9 items-center justify-center rounded-md bg-[#006c49] px-4 py-2 text-sm font-medium text-white hover:bg-[#00563a]"
              >
                Đi tới Hồ sơ vay vốn
              </Link>
            </div>
          ) : (
            <form onSubmit={handleUpload} className="space-y-6">
              {errorMessage && (
                <div className="p-3.5 rounded-lg bg-rose-50 border border-rose-200 flex items-start gap-2.5 text-xs text-rose-700 animate-in fade-in duration-200">
                  <AlertCircle className="h-4 w-4 shrink-0 text-rose-600 mt-0.5" />
                  <div className="flex-1 font-medium">{errorMessage}</div>
                </div>
              )}

              {/* Drag & Drop Area */}
              <div className="border-2 border-dashed border-slate-200 rounded-xl p-8 text-center hover:border-[#006c49] transition-colors bg-slate-50/50">
                <input
                  type="file"
                  id="statement-file-input"
                  className="hidden"
                  accept=".pdf,.png,.jpg,.jpeg,.tiff,.tif,.bmp,.webp,.txt"
                  onChange={handleFileChange}
                  disabled={isLoading}
                />
                <label
                  htmlFor="statement-file-input"
                  className="cursor-pointer flex flex-col items-center justify-center space-y-3"
                >
                  <div className="h-14 w-14 rounded-2xl bg-[#006c49]/10 text-[#006c49] flex items-center justify-center border border-[#006c49]/20">
                    <UploadCloud className="h-7 w-7" />
                  </div>

                  {selectedFile ? (
                    <div className="space-y-1">
                      <div className="text-sm font-bold text-slate-900 flex items-center justify-center gap-1.5">
                        <FileText className="h-4 w-4 text-[#006c49]" />
                        {selectedFile.name}
                      </div>
                      <p className="text-xs text-slate-500">
                        Dung lượng: {(selectedFile.size / (1024 * 1024)).toFixed(2)} MB • Bấm để chọn file khác
                      </p>
                    </div>
                  ) : (
                    <div className="space-y-1">
                      <p className="text-sm font-semibold text-slate-800">
                        Kéo thả file BCTC vào đây hoặc{" "}
                        <span className="text-[#006c49] underline underline-offset-2">chọn từ máy tính</span>
                      </p>
                      <p className="text-xs text-slate-400">
                        Bảng cân đối kế toán, Kết quả kinh doanh và Lưu chuyển tiền tệ
                      </p>
                    </div>
                  )}
                </label>
              </div>

              <div className="pt-2 flex items-center justify-end gap-3 border-t border-slate-100">
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => router.push("/statements")}
                  disabled={isLoading}
                >
                  Hủy bỏ
                </Button>

                <Button
                  type="button"
                  variant="outline"
                  onClick={handleManualEntry}
                  disabled={isLoading}
                  title="Miễn phí - không dùng OCR"
                >
                  Nhập thủ công
                </Button>

                <Button
                  type="submit"
                  className="bg-[#006c49] hover:bg-[#00563a] text-white shadow-xs px-6 h-10 font-semibold"
                  disabled={isLoading || !selectedFile}
                >
                  {isLoading ? (
                    <>
                      <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                      Đang nạp file & khởi tạo...
                    </>
                  ) : (
                    <>
                      Tiếp tục bước 2: Bóc tách OCR
                      <ArrowRight className="h-4 w-4 ml-2" />
                    </>
                  )}
                </Button>
              </div>
            </form>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

