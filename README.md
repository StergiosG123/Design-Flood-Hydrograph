# Design Flood Hydrograph (SCS-CN, SCS UH 484) – International

*Ελληνικά: [μετάβαση στο ελληνικό κείμενο](#ελληνικά)*

Author: Stergios Galanos · Version 2.0 · 2026  
License: see [LICENSE](LICENSE)  

## About

Design Flood Hydrograph (SCS-CN, SCS UH 484) – International is a Python Toolbox for ArcGIS Pro. It produces design flood hydrographs, hyetographs and intensity-duration-frequency (IDF) curve charts, and computes the peak discharge directly and the sediment discharge indirectly for a watershed, straight from the data available in ArcGIS Pro. It uses the Curve Number method and the dimensionless unit hydrograph of the United States Department of Agriculture – Natural Resources Conservation Service (USDA-NRCS) with a peak rate factor (PRF) of 484. It runs on ArcGIS Pro 3.0.3 or later with a Basic license (Python 3.9 or later).

A version for QGIS (3.22 or later) with the same computations is also included.

## Workflow

1. Area-weighted Curve Number (CN) of the watershed from CN polygons, with optional CN increase on burned areas.
2. CN for antecedent moisture conditions AMC I, II and III.
3. Design rainfall for each return period T, with areal reduction.
4. Time of concentration, storm duration and design hyetograph.
5. Effective rainfall with the SCS-CN method (Ia = 0.2 S).
6. SCS unit hydrograph (PRF 484) and convolution.
7. Flood hydrographs for every T × AMC scenario and for the design scenario.
8. Optional Stiny–Herheulidze sediment discharge (Q + G).

## Method options

| Step | Options |
|---|---|
| Rainfall | Koutsoyiannis / Greek EGY IDF formula · Sherman IDF formula · depth-duration-frequency table (CSV, e.g. NOAA Atlas 14) |
| Areal reduction | None · Greece EGY · USA Leclerc & Schaake (1972) · UK FSR/FEH · constant · table |
| Time of concentration | Giandotti · Kirpich · NRCS lag · Témez · user tc · user lag; optional tc(T) |
| Storm duration | Greek FRMP rule (smallest of 6/12/24/48 h ≥ 3·tc) · fixed |
| Storm pattern | Alternating block · worst profile · NRCS 24-h Type I / IA / II / III · user pattern (CSV) |

**Presets:** *Custom (international)* for any country, and *Greece* with the specifications of the Greek Flood Risk Management Plans.

## Installation

- **ArcGIS Pro:** Catalog → Toolboxes → right-click → *Add Toolbox* → select the `.pyt` file.
- **QGIS:** Processing → Toolbox → Python icon → *Add Script to Toolbox…* → select the `.py` file.

## Outputs

CSV tables (scenario summary, hydrographs, rainfall, unit hydrograph, IDF check, hydrologic parameters), PNG charts, the CN × watershed intersection shapefile, and the design peak discharge Qmax and Q + G.

## Limitations

- UK FSR/FEH areal reduction is valid only for watersheds smaller than 100 km².
- The user is responsible for checking the input data and the results and their compliance with the applicable specifications.

## Citation

Stergios Galanos (2026). *Design Flood Hydrograph (SCS-CN, SCS UH 484) – International*, version 2.0.

---

## Ελληνικά

Δημιουργός: Στέργιος Γαλανός · Έκδοση 2.0 · 2026  
Άδεια χρήσης: βλ. [LICENSE](LICENSE)

### Περιγραφή

Το Design Flood Hydrograph (SCS-CN, SCS UH 484) – International είναι ένα Python Toolbox για το ArcGIS Pro. Το εργαλείο παράγει πλημμυρικά υδρογραφήματα σχεδιασμού, υετογράμματα, γραφήματα όμβριων καμπυλών, υπολογίζει άμεσα την παροχή αιχμής και έμμεσα τη στερεοπαροχή λεκανών απορροής απευθείας από τα διαθέσιμα δεδομένα στο περιβάλλον του ArcGIS Pro. Χρησιμοποιεί τη μέθοδο του αριθμού καμπύλης απορροής και το αδιάστατο μοναδιαίο υδρογράφημα της Υπηρεσίας Διατήρησης Φυσικών Πόρων των Η.Π.Α. (USDA-NRCS) με συντελεστή αιχμής 484. Εκτελείται σε ArcGIS Pro 3.0.3 ή νεότερο με άδεια Basic (Python 3.9 ή νεότερη).

Περιλαμβάνεται και έκδοση για QGIS (3.22 ή νεότερο) με τους ίδιους υπολογισμούς.

### Διαδικασία

1. Σταθμισμένος αριθμός καμπύλης (CN) της λεκάνης από πολύγωνα CN, με προαιρετική αύξηση στις καμένες εκτάσεις.
2. CN για συνθήκες προηγούμενης υγρασίας AMC I, II και III.
3. Βροχή σχεδιασμού για κάθε περίοδο επαναφοράς T, με επιφανειακή απομείωση.
4. Χρόνος συρροής, διάρκεια καταιγίδας και υετόγραμμα σχεδιασμού.
5. Ενεργός βροχή με τη μέθοδο SCS-CN (Ia = 0,2 S).
6. Μοναδιαίο υδρογράφημα SCS (PRF 484) και συνέλιξη.
7. Πλημμυρογραφήματα για κάθε σενάριο T × AMC και για το σενάριο σχεδιασμού.
8. Προαιρετικά στερεοπαροχή Stiny–Herheulidze (Q + G).

### Επιλογές μεθόδων

| Βήμα | Επιλογές |
|---|---|
| Βροχή | Όμβριες καμπύλες Κουτσογιάννη / ΕΓΥ · Όμβριες καμπύλες Sherman · Πίνακας ύψους–διάρκειας–συχνότητας (CSV, π.χ. NOAA Atlas 14) |
| Επιφανειακή απομείωση | Καμία · Ελλάδα ΕΓΥ · ΗΠΑ Leclerc & Schaake (1972) · Ηνωμένο Βασίλειο FSR/FEH · σταθερός συντελεστής · πίνακας |
| Χρόνος συρροής | Giandotti · Kirpich · NRCS lag · Témez · τιμή tc από τον χρήστη · χρόνος υστέρησης από τον χρήστη· προαιρετικά tc(T) |
| Διάρκεια καταιγίδας | Κανόνας ΣΔΚΠ (η μικρότερη από 6/12/24/48 h ≥ 3·tc) · σταθερή |
| Κατανομή βροχής | Εναλλασσόμενα μπλοκ · δυσμενέστερη κατανομή · NRCS 24 ωρών Type I / IA / II / III · κατανομή χρήστη (CSV) |

**Προεπιλογές:** *Custom (international)* για οποιαδήποτε χώρα και *Greece* με τις προδιαγραφές των Σχεδίων Διαχείρισης Κινδύνων Πλημμύρας.

### Εγκατάσταση

- **ArcGIS Pro:** Catalog → Toolboxes → δεξί κλικ → *Add Toolbox* → το αρχείο `.pyt`.
- **QGIS:** Processing → Toolbox → εικονίδιο Python → *Add Script to Toolbox…* → το αρχείο `.py`.

### Αποτελέσματα

Πίνακες CSV (σύνοψη σεναρίων, υδρογραφήματα, βροχή, μοναδιαίο υδρογράφημα, έλεγχος όμβριων καμπυλών, υδρολογικές παράμετροι), διαγράμματα PNG, shapefile της τομής CN × λεκάνης, παροχή αιχμής σχεδιασμού Qmax και Q + G.

### Περιορισμοί

- Η επιφανειακή απομείωση UK FSR/FEH ισχύει μόνο για λεκάνες μικρότερες από 100 km².
- Ο χρήστης είναι υπεύθυνος για τον έλεγχο των δεδομένων εισόδου και των αποτελεσμάτων και για τη συμφωνία τους με τις ισχύουσες προδιαγραφές.

### Αναφορά

Στέργιος Γαλανός (2026). *Design Flood Hydrograph (SCS-CN, SCS UH 484) – International*, έκδοση 2.0.
