# Bảng phát hiện stack

Framework có pack riêng (Django, FastAPI, Odoo, Spring Boot, Vue 3 + TS...) → lệnh và quy tắc chi tiết ở [packs/](packs/README.md); bảng dưới là mặc định khi không có pack.

| File | Stack | build | test | lint | format (nếu đã cấu hình) |
|---|---|---|---|---|---|
| `package.json` | Node / JS / TS | `npm run build` | `npm test` | `npm run lint` | `npx prettier --write .` |
| `pom.xml` | Java (Maven) | `mvn -B package -DskipTests` | `mvn -B test` | `mvn -B verify` | `mvn spotless:apply` |
| `build.gradle(.kts)` | Java / Kotlin (Gradle) | `./gradlew build -x test` | `./gradlew test` | `./gradlew check` | `./gradlew spotlessApply` |
| `*.csproj`, `*.sln` | .NET | `dotnet build` | `dotnet test` | `dotnet format --verify-no-changes` | `dotnet format` |
| `pyproject.toml`, `requirements.txt` | Python | — | `pytest` | `ruff check .` | `ruff format .` |
| `go.mod` | Go | `go build ./...` | `go test ./...` | `go vet ./...` | `gofmt -w .` |
| `composer.json` | PHP | — | `vendor/bin/phpunit` | `vendor/bin/phpstan analyse` | `vendor/bin/php-cs-fixer fix` |
| `Cargo.toml` | Rust | `cargo build` | `cargo test` | `cargo clippy` | `cargo fmt` |
| `pubspec.yaml` | Flutter / Dart | `flutter build` | `flutter test` | `flutter analyze` | `dart format .` |
| `__manifest__.py` (addon) | Odoo | — | `odoo-bin ... --test-enable` — xem [packs/odoo.md](packs/odoo.md) | `ruff check .` | — |
| `Gemfile` | Ruby | — | `bundle exec rspec` | `bundle exec rubocop` | `bundle exec rubocop -a` |

Package manager Node: `pnpm-lock.yaml` → `pnpm`, `yarn.lock` → `yarn`, `bun.lockb` → `bun`; thay `npm` tương ứng.
Python: dùng `poetry run` / `uv run` nếu có `poetry.lock` / `uv.lock`.

## Index SCIP (`scip_index`, tùy chọn)

Nơi gọi chính xác như Find Usages của IDE cho `scripts/impact.py` (xem [codebase-analysis](codebase-analysis.md)). Lệnh phải ghi `.sdlc/index/index.scip`; `code_index.py build` chạy nó. Cả bảng đã chạy thử (12/2026). Pack có dòng `scip_index` riêng → theo pack.

| Stack | scip_index | Cài / yêu cầu |
|---|---|---|
| Python | `npx -y @sourcegraph/scip-python index . --output .sdlc/index/index.scip` | Node; chạy trong venv dự án (cần `pip`). Repo chưa có commit → thêm `--project-name x --project-version 0` |
| TypeScript, React (TSX), Vue | `npx -y @sourcegraph/scip-typescript index --output .sdlc/index/index.scip` | Node + `tsconfig.json`. Monorepo: `--pnpm-workspaces` / `--yarn-workspaces`. `.vue` không được index → grep |
| JavaScript, React (JSX) | như trên + `--infer-tsconfig` | không cần `tsconfig.json` |
| Java / Kotlin / Scala | `cs launch com.sourcegraph:scip-java_2.13:latest.stable -- index --output .sdlc/index/index.scip` | [coursier](https://get-coursier.io), JDK có `javac` (`cs java-home --jvm temurin:21`), `mvn` / `gradle` trên PATH |
| Go | `go run github.com/scip-code/scip-go/cmd/scip-go@latest --output .sdlc/index/index.scip` | Go; module đã chuyển từ `sourcegraph/scip-go` sang `scip-code/scip-go` |
| .NET (C#, VB) | `scip-dotnet index --output .sdlc/index/index.scip` | .NET SDK; cài: `dotnet tool install --global scip-dotnet` |

Nên ghim phiên bản (`@sourcegraph/scip-python@<ver>`, `scip-go@<ver>`, `scip-java_2.13:<ver>`) thay vì `latest` để kết quả lặp lại được.

## Lệnh giới hạn theo file đã sửa (`test_changed`, `lint_changed`)

Hook health check (khi `implementer` kết thúc) chỉ chạy test / lint liên quan tới file agent đã sửa. Placeholder: `{files}` file code đã sửa · `{test_files}` file test liên quan · `{packages}` (Go) · `{test_classes}` / `{test_classes_csv}` · `{gradle_tests}` · `{dotnet_filter}` (chi tiết: `scripts/test_scope.py`). Test liên quan tìm theo quy ước tên: `test_foo.py` / `foo_test.py`, `foo.test.ts` / `foo.spec.ts`, `FooTest.java`, `FooTests.cs`, `foo_test.go`, `foo_spec.rb`, `FooTest.php`.

| Stack / tool | test_changed | lint_changed |
|---|---|---|
| Jest | `npx jest --findRelatedTests {files} --passWithNoTests` | `npx eslint {files}` |
| Vitest | `npx vitest related {files} --run --passWithNoTests` | `npx eslint {files}` |
| pytest | `pytest {test_files}` | `ruff check {files}` |
| Maven | `mvn -B test -Dtest={test_classes_csv} -Dsurefire.failIfNoSpecifiedTests=false` | — |
| Gradle | `./gradlew test {gradle_tests}` | — |
| .NET | `dotnet test --filter "{dotnet_filter}"` | `dotnet format --verify-no-changes --include {files}` |
| Go | `go test {packages}` | `go vet {packages}` |
| RSpec | `bundle exec rspec {test_files}` | `bundle exec rubocop {files}` |
| PHPUnit | `vendor/bin/phpunit {test_files}` | `vendor/bin/phpstan analyse {files}` |
| Rust | `cargo test` (theo crate — để trống, dùng lệnh đầy đủ) | `cargo clippy` |

Jest / Vitest tự tìm test liên quan qua import (chính xác hơn quy ước tên). Toàn bộ test suite vẫn chạy ở `/sdlc-builder:test unit` và trong CI.

## Kết quả test thật (`test_report`)

`scripts/junit_report.py run [<bộ>]` chạy `stack.commands.test_report` (hoặc `test_report_<bộ>`), đọc JUnit XML, lưu kèm vân tay source; gate (dòng `test-report`) và ma trận truy vết dùng kết quả này thay cho chữ agent ghi. Lệnh chạy **toàn bộ** test, ghi XML vào `{report}`. pytest và Vitest đã chạy thử (12/2026); dòng khác theo tài liệu của tool → chạy thử khi init, sai thì sửa.

| Tool | test_report | Cần thêm |
|---|---|---|
| pytest | `pytest --junitxml={report}/junit.xml` | — |
| Vitest | `npx vitest run --reporter=default --reporter=junit --outputFile.junit={report}/junit.xml` | — |
| Jest | `JEST_JUNIT_OUTPUT_DIR={report} JEST_JUNIT_ADD_FILE_ATTRIBUTE=true npx jest --reporters=default --reporters=jest-junit` | `jest-junit` |
| Playwright (`test_report_e2e`) | `PLAYWRIGHT_JUNIT_OUTPUT_NAME={report}/e2e.xml npx playwright test --reporter=junit` | app đang chạy |
| Maven | `mvn -B test` | `test.junit_paths: ["**/target/surefire-reports/*.xml"]` |
| Gradle | `./gradlew cleanTest test` (không có `cleanTest` → Gradle bỏ qua test đã chạy, XML không mới) | `test.junit_paths: ["**/build/test-results/**/*.xml"]` |
| Go | `gotestsum --junitfile {report}/junit.xml ./...` | `gotestsum` |
| PHPUnit | `vendor/bin/phpunit --log-junit {report}/junit.xml` | — |
| RSpec | `bundle exec rspec -f p -f RspecJunitFormatter -o {report}/junit.xml` | `rspec_junit_formatter` |

Nối test với test case: tên test chứa ID (`UT-012 ...`, hoặc `test_ut_012_...` khi ngôn ngữ không cho dấu gạch ngang), hoặc cột Refer ghi `đường/dẫn/file::tên_test`. Hai cách đều không khớp → case bị báo "không có trong báo cáo".
