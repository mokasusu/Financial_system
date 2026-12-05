"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";

export default function OnboardingRedirectPage() {
  const router = useRouter();
  useEffect(() => {
    router.replace("/loan-applications?new=1");
  }, [router]);
  return null;
}
