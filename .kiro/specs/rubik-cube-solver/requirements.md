# Requirements Document

## Introduction

Bu belge, Python tabanlı uçtan uca çalışan bir "Rubik Küp Çözücü" uygulamasının gereksinimlerini tanımlar. Uygulama; bilgisayarlı görü ile küpün altı yüzünü kamera üzerinden tarar, renkleri HSV uzayında sınıflandırır, küpün durumunu yapılandırır, Kociemba algoritması ile çözümü hesaplar ve kullanıcıya animasyonlu, adım adım rehberlik sağlar. Sistem modern, modüler ve nesne yönelimli (OOP) bir mimariye sahiptir; her modül bağımsız sorumluluk taşır ve test edilebilir biçimde tasarlanır.

Hedef; terminalden başlatılan, gerçek zamanlı çalışan, ışık koşullarına dayanıklı, kullanıcı hatalarını tolere eden ve görsel olarak rehberlik sunan bir çözücüdür. Animasyon motoru, kullanıcının her hamlesini doğrulayarak ilerler ve çözüm sonunda istatistikleri raporlar.

## Glossary

- **System**: Uçtan uca Rubik küp çözücü uygulaması (tüm modüllerin birleşimi).
- **CLI**: Terminal üzerinden çalışan komut satırı arayüzü; uygulama başlangıç noktası.
- **Camera_Manager**: Bağlı kameraları listeleyen, seçilen kamerayı açan, kareleri yakalayan modül (`camera_manager.py`).
- **Cube_Detector**: Kameradan gelen karede küp yüzeyini tespit eden, 3x3 ızgaraya hizalayan modül (`cube_detector.py`).
- **Color_Classifier**: 3x3 ızgaradaki her hücrenin rengini HSV uzayında altı standart küp rengine (white, yellow, red, orange, green, blue) sınıflandıran modül (`color_classifier.py`).
- **Cube_State**: Altı yüzün renk verilerini içsel bir veri yapısında tutan, Kociemba formatına dönüştürebilen modül (`cube_state.py`).
- **Solver**: Kociemba kütüphanesini kullanarak çözüm hamle dizisini üreten modül (`solver.py`).
- **Animation_Engine**: Hamleleri görsel olarak gösteren, oklar/renkli kaplamalar/metin rehberliği üreten modül (`animation_engine.py`).
- **UI**: Kullanıcı arayüzü bileşenleri; kamera görüntüsü üzerine HUD, durum mesajları ve son ekranları çizer (`ui.py`).
- **Main**: Tüm modülleri birleştiren giriş noktası (`main.py`).
- **Face**: Küpün altı yüzünden biri (U=Up, D=Down, F=Front, B=Back, L=Left, R=Right).
- **Facelet**: Bir yüzdeki 3x3 ızgaranın tek bir hücresi (toplam 54 facelet).
- **Cube_State_String**: Kociemba algoritmasının kabul ettiği 54 karakterlik yüz harfli (U/R/F/D/L/B) durum dizesi.
- **Move**: Tek bir hamle (örn. R, R', R2); yüz harfi ve modifikatörden oluşur.
- **Move_List**: Çözüm için sıralı hamleler listesi.
- **Clockwise_Turn**: Yüze bakarken saat yönünde 90° döndürme (örn. R).
- **Counter_Clockwise_Turn**: Yüze bakarken saat yönünün tersine 90° döndürme (örn. R').
- **Double_Turn**: 180° döndürme (örn. R2).
- **HSV**: Hue/Saturation/Value renk uzayı.
- **FPS**: Saniyede işlenen kare sayısı (frames per second).
- **Round_Trip**: Bir veri yapısının kodlanıp tekrar çözüldüğünde aynı veriyi vermesi özelliği.
- **Kociemba_Library**: Two-phase algoritmasını uygulayan üçüncü taraf Python kütüphanesi.

## Requirements

### Requirement 1: Uygulama Başlatma ve Kamera Seçimi

**User Story:** Geliştirici/kullanıcı olarak, uygulamayı terminalden başlatıp bağlı kameralardan birini seçmek istiyorum, böylece doğru kamerayı kullanarak küpü tarayabilirim.

#### Acceptance Criteria

1. WHEN the user runs the start command in the terminal, THE Main SHALL initialize the System and display a numbered list of connected cameras.
2. WHEN the camera list is displayed, THE CLI SHALL prompt the user to select a camera by index.
3. WHEN the user enters a valid camera index, THE Camera_Manager SHALL open the selected camera and start capturing frames.
4. IF the user enters an invalid camera index, THEN THE CLI SHALL display an error message and re-prompt for a valid index.
5. IF no cameras are detected on the host system, THEN THE CLI SHALL display a "no camera detected" message and exit with a non-zero status code.
6. WHILE the camera is open, THE Camera_Manager SHALL deliver frames at a rate greater than or equal to 15 FPS on the configured target hardware.

### Requirement 2: Canlı Kamera Görüntüsü ve Yüz Tarama Akışı

**User Story:** Kullanıcı olarak, küpün her yüzünü kameraya tek tek göstererek tarayabilmek istiyorum, böylece tüm küp durumunu eksiksiz toplayabilirim.

#### Acceptance Criteria

1. WHILE the camera is open, THE UI SHALL render the live camera feed in a window at a rate greater than or equal to 15 FPS.
2. THE UI SHALL display the name of the currently expected face (one of U, R, F, D, L, B) on the live feed.
3. WHEN the user confirms the current face capture, THE Cube_Detector SHALL extract the 3x3 facelet colors and store them in the Cube_State for that face.
4. WHEN a face has been recorded, THE UI SHALL display a confirmation message indicating which face was just recorded.
5. THE System SHALL require all six faces (U, R, F, D, L, B) to be recorded before constructing the complete Cube_State.
6. WHEN all six faces have been recorded, THE Cube_State SHALL produce a 54-character Cube_State_String in Kociemba format.

### Requirement 3: 3x3 Izgara Tespiti ve Otomatik Hizalama

**User Story:** Kullanıcı olarak, küpü kameraya tam hizalamadan da tarayabilmek istiyorum, böylece kullanım kolaylaşır.

#### Acceptance Criteria

1. WHEN a frame is received, THE Cube_Detector SHALL attempt to locate the cube face and identify a 3x3 grid of facelets.
2. WHILE the cube face is partially misaligned within a tolerance of plus or minus 15 degrees rotation, THE Cube_Detector SHALL auto-align the detected grid before sampling colors.
3. IF the Cube_Detector cannot locate a 3x3 grid in the current frame, THEN THE UI SHALL display an "align cube" guidance message and the System SHALL not record the face.
4. WHEN a 3x3 grid is detected, THE UI SHALL overlay the grid outline on the live feed.
5. THE Cube_Detector SHALL sample each facelet color from the central region of the corresponding grid cell to reduce edge artifacts.

### Requirement 4: HSV Tabanlı Renk Sınıflandırma

**User Story:** Kullanıcı olarak, farklı ışık koşullarında bile renklerin doğru tanınmasını istiyorum, böylece tarama güvenilir olur.

#### Acceptance Criteria

1. WHEN a facelet sample is provided, THE Color_Classifier SHALL convert the sample from BGR to HSV before classification.
2. THE Color_Classifier SHALL classify each facelet as exactly one of the six cube colors: white, yellow, red, orange, green, blue.
3. WHILE classifying a facelet, THE Color_Classifier SHALL use HSV thresholds that are calibrated for ambient light variation between 200 lux and 1500 lux.
4. WHEN classification confidence for a facelet is below 0.6 on a 0.0 to 1.0 scale, THE Color_Classifier SHALL mark the facelet as "uncertain".
5. IF a facelet is marked uncertain, THEN THE UI SHALL highlight that facelet on the overlay and prompt the user to re-scan the face.
6. THE Color_Classifier SHALL ensure that for any captured face the count of each color across the 3x3 grid does not exceed 9, and across all six faces each color appears exactly 9 times.

### Requirement 5: Yeniden Tarama ve Düzeltme

**User Story:** Kullanıcı olarak, yanlış okunan bir yüzü yeniden tarayabilmek istiyorum, böylece veri hatalarını düzeltebilirim.

#### Acceptance Criteria

1. WHEN a face capture is complete, THE UI SHALL display the captured 3x3 colors and prompt the user to confirm or re-scan.
2. WHEN the user chooses to re-scan, THE System SHALL discard the previously captured colors for that face and return to the capture step for the same face.
3. WHEN the user confirms the captured colors, THE Cube_State SHALL persist those colors for the face and advance to the next expected face.
4. IF the assembled Cube_State_String fails the Kociemba validation (e.g., color counts or center colors invalid), THEN THE UI SHALL display the validation error and offer the user the option to re-scan one or more specific faces.

### Requirement 6: Kociemba Algoritması ile Çözüm Üretme

**User Story:** Kullanıcı olarak, taranan küp durumundan çözüm hamlelerini almak istiyorum, böylece küpü çözebilirim.

#### Acceptance Criteria

1. WHEN the Cube_State_String is valid, THE Solver SHALL invoke the Kociemba_Library to compute a Move_List that solves the cube.
2. THE Solver SHALL return the Move_List as an ordered sequence of Moves where each Move is one of {U, U', U2, R, R', R2, F, F', F2, D, D', D2, L, L', L2, B, B', B2}.
3. WHEN the Move_List is produced, THE CLI SHALL print the Move_List to the terminal in a human-readable format.
4. IF the Cube_State represents an already-solved cube, THEN THE Solver SHALL return an empty Move_List and THE UI SHALL display a "cube already solved" message.
5. IF the Kociemba_Library fails to find a solution within 10 seconds, THEN THE Solver SHALL return an error and THE UI SHALL display a "solution not found" message with an option to re-scan.

### Requirement 7: Çözüm Serileştirme ve Round-Trip Doğrulama

**User Story:** Geliştirici olarak, küp durumunun ve hamle listesinin serileştirilip yeniden okunduğunda aynı veri olarak korunmasını istiyorum, böylece kayıt/yeniden yükleme güvenilir olur.

#### Acceptance Criteria

1. THE Cube_State SHALL provide a serializer that produces a Cube_State_String from internal facelet data.
2. THE Cube_State SHALL provide a parser that constructs internal facelet data from a Cube_State_String.
3. FOR ALL valid internal facelet datasets, parsing the result of serializing SHALL produce data equivalent to the original (round-trip property).
4. THE Solver SHALL provide a serializer that converts a Move_List into a whitespace-separated move string.
5. THE Solver SHALL provide a parser that converts a whitespace-separated move string into a Move_List.
6. FOR ALL valid Move_Lists, parsing the result of serializing SHALL produce a Move_List equivalent to the original (round-trip property).

### Requirement 8: Hamle Animasyonu ve Görsel Rehberlik

**User Story:** Kullanıcı olarak, her hamlenin hangi yüzü hangi yönde döndürmem gerektiğini animasyonla görmek istiyorum, böylece çözümü uygulamak kolaylaşır.

#### Acceptance Criteria

1. WHEN a Move is presented, THE Animation_Engine SHALL display the target Face on the cube visualization.
2. WHEN the Move is a Clockwise_Turn, THE Animation_Engine SHALL render an arrow indicating clockwise rotation on the target Face.
3. WHEN the Move is a Counter_Clockwise_Turn, THE Animation_Engine SHALL render an arrow indicating counter-clockwise rotation on the target Face.
4. WHEN the Move is a Double_Turn, THE Animation_Engine SHALL render a double-arrow or 180-degree indicator on the target Face.
5. THE UI SHALL display textual guidance for each Move (e.g., "Rotate R face clockwise") synchronized with the visual indicator.
6. WHEN transitioning between two consecutive Moves, THE Animation_Engine SHALL render a transition lasting between 200 and 600 milliseconds.
7. WHERE the optional 3D rendering feature is enabled, THE Animation_Engine SHALL render the cube using PyGame or OpenGL with the same Move semantics as the 2D mode.

### Requirement 9: Hamle Doğrulama ve Otomatik İlerleme

**User Story:** Kullanıcı olarak, doğru hamleyi yaptığımda sistemin otomatik olarak bir sonraki hamleye geçmesini istiyorum, böylece akıcı bir deneyim yaşarım.

#### Acceptance Criteria

1. WHILE the System is waiting for the user to perform the current Move, THE Cube_Detector SHALL continuously sample the cube state from the live feed.
2. WHEN the detected cube state matches the expected post-Move state, THE System SHALL advance to the next Move in the Move_List.
3. IF the detected cube state matches a state that would result from a different Move than expected, THEN THE UI SHALL display a "wrong rotation" warning that names the expected Move.
4. WHILE waiting for a Move, THE UI SHALL display a progress indicator showing current Move index and total Move count.
5. WHEN the final Move is verified as performed, THE System SHALL transition to the completion screen.

### Requirement 10: Çözüm İstatistikleri ve Tamamlama Ekranı

**User Story:** Kullanıcı olarak, çözüm tamamlandığında performans istatistiklerimi ve modern bir tamamlama ekranı görmek istiyorum, böylece deneyimimi değerlendirebilirim.

#### Acceptance Criteria

1. WHEN the cube is verified as solved, THE UI SHALL display a "Cube Solved Successfully" completion screen.
2. THE System SHALL record total move count, total solve time in seconds, and average time per move in seconds.
3. WHEN the completion screen is shown, THE UI SHALL display total move count, total solve time, and average time per move.
4. THE CLI SHALL also print the same statistics to the terminal in a human-readable format.
5. THE System SHALL compute average time per move as total solve time divided by total move count, where total move count is greater than zero.
6. IF total move count is zero (already solved), THEN THE UI SHALL display "no moves required" instead of an average time.

### Requirement 11: Modüler Mimari ve Kod Kalitesi

**User Story:** Geliştirici olarak, projenin modüler ve nesne yönelimli olmasını istiyorum, böylece bakım ve genişletme kolaylaşır.

#### Acceptance Criteria

1. THE System SHALL implement each of the following modules as a separate Python file with a single primary class: `camera_manager.py`, `cube_detector.py`, `color_classifier.py`, `cube_state.py`, `solver.py`, `animation_engine.py`, `ui.py`, `main.py`.
2. THE System SHALL expose each primary class with a documented public interface using Python docstrings.
3. THE Main SHALL be the only module that wires together the other modules at runtime.
4. THE System SHALL avoid circular imports between modules.
5. THE System SHALL include a `requirements.txt` file listing all third-party dependencies with pinned versions.

### Requirement 12: Performans ve Gerçek Zamanlılık

**User Story:** Kullanıcı olarak, kamera akışının ve animasyonların akıcı olmasını istiyorum, böylece kullanıcı deneyimi iyi olur.

#### Acceptance Criteria

1. WHILE the camera feed is active, THE System SHALL process and render frames at a rate greater than or equal to 15 FPS on the configured target hardware.
2. WHEN classifying a single face's nine facelets, THE Color_Classifier SHALL complete classification within 50 milliseconds on the configured target hardware.
3. WHEN computing a solution, THE Solver SHALL return a Move_List within 10 seconds for any solvable Cube_State.
4. WHILE animating a Move, THE Animation_Engine SHALL maintain a render rate greater than or equal to 30 FPS.

### Requirement 13: Hata İşleme ve Dayanıklılık

**User Story:** Kullanıcı olarak, beklenmeyen durumlarda uygulamanın bilgilendirici mesajlar göstermesini istiyorum, böylece sorunları anlayıp düzeltebilirim.

#### Acceptance Criteria

1. IF the camera disconnects during operation, THEN THE Camera_Manager SHALL emit a "camera disconnected" error and THE UI SHALL display a recovery prompt.
2. IF the Color_Classifier produces an invalid combination of colors (e.g., more than nine facelets of one color across the entire cube), THEN THE Cube_State SHALL reject the data and THE UI SHALL prompt for re-scan.
3. IF the user interrupts the program (e.g., Ctrl+C) during scanning or solving, THEN THE Main SHALL release the camera resource and exit with a non-zero status code.
4. WHEN the Solver raises an exception from the Kociemba_Library, THE Main SHALL catch the exception, log a descriptive error message, and present a re-scan option to the user.

### Requirement 14: Kurulum, Çalıştırma ve Dokümantasyon

**User Story:** Geliştirici olarak, projeyi kolayca kurup çalıştırabilmek istiyorum, böylece hızlı başlayabilirim.

#### Acceptance Criteria

1. THE System SHALL provide a `README` document containing installation steps, run commands, and sample terminal output.
2. THE README SHALL list the supported Python version range and operating systems.
3. THE README SHALL include the exact terminal command to start the application.
4. THE README SHALL include a sample terminal session showing camera selection, scanning prompts, and printed Move_List.
5. THE System SHALL provide each module with a top-of-file docstring describing its responsibility and public classes.
