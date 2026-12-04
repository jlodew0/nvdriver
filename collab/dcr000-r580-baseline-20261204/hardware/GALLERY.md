# PH400 (Tesla P100 PCIe 16 GB) — hardware photo gallery

**Status: draft for operator review — not published.** The review gates
at the end must pass before this gallery leaves the package branch.

## Provenance and method

- All images are derived from the operator's archived disassembly
  photographs of the same physical Tesla P100 PCIe 16 GB (PH400 SKU
  201), taken and reassembled earlier; the board was not reopened for
  this package.
- The identification close-ups are cropped from the exact pixel regions
  recorded during the earlier board analysis (EXIF-oriented
  coordinates; rotation applied as recorded). The two overviews are
  downscaled to 1920 px.
- Every derivative was re-encoded: GPS and all EXIF metadata (camera,
  lens, timestamps, location) are stripped. Only the JPEG quantization
  tables remain, which carry no information about the photograph.
- Photographs that show the board's serial/barcode labels (the assembly
  label view, factory BIOS label, cooler and backplate sticker views)
  are **not included**; their identified contents are listed as text
  under "Views withheld" below.
- Original photographs and SHA-256 preservation copies remain in the
  operator's private archive.

## Board overviews

| Image | Caption |
| --- | --- |
| ![front overview](img/front-overview.jpg) | **Front (GPU face), disassembled.** The GP100 package sits between two rows of R21-marked power-stage housings (nine on the auxiliary-inlet side, seven on the bracket side). One populated side-entry 8-pin auxiliary inlet (J15) and unpopulated connector footprints at the bracket end are visible. |
| ![rear overview](img/rear-overview.jpg) | **Rear face, disassembled.** The multiphase PWM controllers (U513 NCP4206, U516/U31 NCP81174), four 81162 phase doublers, the STM32F051C8T6 MCU region, the ICS 9DB433AGLF clock buffer and the PCIe clock components are located on this side. |

## Board revision and identification close-ups

| Image | Caption |
| --- | --- |
| ![PCB artwork](img/pcb-artwork-180-1H400-DAAB-C02.jpg) | **PCB artwork marking `180-1H400-DAAB-C02`** — the board/PCB-revision identifier, printed at the board edge (recorded reading window, rotated 180°). |
| ![Model silkscreen](img/board-model-PH400-silkscreen.jpg) | **Bare-board model silkscreen `PH400`** (rear face). The same model designation is repeated on the assembled regulatory label; the cooler sticker adds SKU 201. |
| ![Die marking](img/die-GP100-892-A1.jpg) | **Die/package marking `GP100-892-A1`**, with the four flanking rectangles consistent with the four HBM2 stacks of the GP100 package. |
| ![U513 NCP4206](img/u513-NCP4206.jpg) | **U513: `NCP4206`** multiphase buck PWM controller (rear face). |
| ![U12 W25Q40EWNIG](img/u12-W25Q40EWNIG.jpg) | **U12: Winbond `25Q40EWNIG`**, 4 Mbit SOIC-8 serial NOR (date mark 1703; recorded reading window, rotated 90°). Compatible with the VBIOS storage role; physical contents were not read. |

## Visible component identifiers (summary)

| Designator | Marking read | In gallery |
| --- | --- | --- |
| G1 (silicon) | GP100-892-A1 | yes (die close-up) |
| PCB artwork | 180-1H400-DAAB-C02 | yes |
| Bare-PCB silkscreen / regulatory label | PH400 (cooler sticker: SKU 201) | yes (silkscreen) |
| Assembly label | 699-2H400-0201-500, suffix D | no (withheld view) |
| U513 | NCP4206 | yes |
| U516 (rear), U31 (front) | NCP81174 | no (text only) |
| U536, U537, U545, U546 | 81162 (onsemi NCP81162) | no (text only) |
| U29, U33 | INA3221 | no (text only) |
| R56, R57 | R002 (2 mΩ nominal marking) | no (text only) |
| U507 | STM32F051C8T6 | no (text only) |
| U13 | IDT5V41068APGGI | no (text only) |
| U543 | ICS 9DB433AGLF | no (text only) |
| U12 | W25Q40EWNIG | yes |
| Cooler stamp | 097-0097-200 | no (withheld view) |
| Backplate marking | 367-0385-200 (T01 C01 M03, 03-24-2017) | no (withheld view) |
| Factory BIOS label | 86.00.3A.00.03 (matches live NVML readback) | no (withheld view) |

## Views withheld

The following archived photographs are excluded from the public gallery
because they show serial numbers or barcodes; their identified contents
are preserved as text above: the assembly-label photograph, the factory
BIOS label, the cooler sticker and backplate photographs, and any
second-label views. The board serial and GPU UUID remain withheld
throughout this package.

## Derivative integrity

| File | Dimensions | SHA-256 (first 16 hex) |
| --- | --- | --- |
| img/front-overview.jpg | 1920×1081 | D99FB432A4853CC1 |
| img/rear-overview.jpg | 1920×1081 | DF27432977B75262 |
| img/pcb-artwork-180-1H400-DAAB-C02.jpg | 900×150 | 72B2F35D4D5E6C35 |
| img/board-model-PH400-silkscreen.jpg | 1180×390 | 753FC0F805B0CE5E |
| img/die-GP100-892-A1.jpg | 2200×1840 | 836304DD60996273 |
| img/u513-NCP4206.jpg | 850×700 | 006FD89F36E77AFB |
| img/u12-W25Q40EWNIG.jpg | 425×470 | 61F310F735BE4A57 |

## Review gates (must pass before publication)

- [ ] Operator visually confirmed that no serial number or barcode is
      visible in the two overview images. (The identification close-ups
      are cropped to the recorded marking regions and carry no serials;
      the label/sticker views were excluded.)
- [ ] Operator approved the captions, the component table and the
      withheld-view list.
