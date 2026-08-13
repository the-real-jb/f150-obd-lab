# Diagnostic Source Policy

`f150-obd-lab` is Ford-first, standards-backed, and provenance-aware.

## Authority order

1. Ford/Motorcraft Service and Ford Service Content / TSBs for Ford-specific procedures and state-changing operations.
2. SAE J1979 (period-appropriate revision) for legislated OBD-II services and PIDs.
3. SAE J2190 for Ford-era enhanced diagnostic semantics.
4. ISO 15765 material for CAN transport semantics with edition/applicability recorded.
5. Operation CHARM exact-vehicle service-manual mirror for normalized factual extraction and cross-reference.
6. Vehicle-observed experimental data.

## Safety rule

> A decoded value may be experimental; a write may not be. A Ford-specific write becomes executable only after its command, meaning, applicability, prerequisites, and expected response are tied to authoritative Ford/SAE documentation and covered by a read-back or post-condition test.

## Copyright / redistribution

Store normalized facts, locators, source URLs, retrieval dates, and hashes where appropriate. Do not vendor copyrighted Ford, SAE, or ISO manuals/standards into this repository unless redistribution rights are explicit.

## Key references

- Motorcraft Service: https://www.motorcraftservice.com/
- Ford Service Content: https://www.fordservicecontent.com/
- SAE J1979_200204: https://saemobilus.sae.org/standards/j1979_200204-e-e-diagnostic-test-modes-equivalent-iso-dis-15031-5april-30-2002
- SAE J2190_199306: https://saemobilus.sae.org/standards/j2190_199306-enhanced-e-e-diagnostic-test-modes
- ISO 15765-2:2004 metadata: https://www.iso.org/standard/33616.html
- Exact vehicle mirror: https://charm.li/Ford/2004/F%20150%202WD%20Pickup%20V8-5.4L%20SOHC%20VIN%205/Repair%20and%20Diagnosis/
