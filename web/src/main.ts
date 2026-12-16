import { attachFileInput } from "./report.js";

const input = document.querySelector<HTMLInputElement>("#report-file");
const output = document.querySelector<HTMLElement>("#report-output");
if (!input || !output) throw new Error("Required report viewer elements are missing");
attachFileInput(input, output);
