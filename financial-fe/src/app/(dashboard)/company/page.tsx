"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";

export default function LegacyCompanyRedirectPage() {
  const router = useRouter();
  useEffect(() => {
    router.replace("/loan-applications");
  }, [router]);
  return null;
}
