import { describe, expect, it } from "vitest";
import { lines, validateCV } from "./format";

describe("CV input boundaries", () => {
  const file = (name: string, size: number) => ({ name, size }) as File;
  it("accepts case insensitive PDF/DOCX and rejects legacy DOC", () => {
    expect(validateCV(file("cv.PDF", 100))).toBeNull();
    expect(validateCV(file("cv.docx", 5 * 1024 * 1024))).toBeNull();
    expect(validateCV(file("cv.doc", 100))).toContain("Chưa hỗ trợ DOC");
    expect(validateCV(file("cv.pdf.exe", 100))).not.toBeNull();
  });
  it("rejects empty and oversized files", () => {
    expect(validateCV(file("cv.pdf", 0))).not.toBeNull();
    expect(validateCV(file("cv.pdf", 5 * 1024 * 1024 + 1))).not.toBeNull();
  });
  it("normalizes line-oriented job input", () => {
    expect(lines("  React  \n\n TypeScript\r\n ")).toEqual([
      "React",
      "TypeScript",
    ]);
  });
});
