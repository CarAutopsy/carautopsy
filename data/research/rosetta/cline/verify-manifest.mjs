import fs from "node:fs";
import crypto from "node:crypto";
console.log("manifest.json sha256:", crypto.createHash("sha256").update(fs.readFileSync("manifest.json")).digest("hex"));
