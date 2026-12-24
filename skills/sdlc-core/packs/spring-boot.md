# spring-boot

extends: — · options: `java_version`, `spring_boot_version`, `build` (maven | gradle), `persistence` (jpa | mybatis | jdbc)

## Nhận diện

`pom.xml` có `spring-boot-starter-parent` / `spring-boot-starter-*`, hoặc `build.gradle*` có plugin `org.springframework.boot`. Migration: `flyway-core` / `liquibase-core`.

## Lệnh

| | Maven | Gradle |
|---|---|---|
| build | `./mvnw -B package -DskipTests` | `./gradlew build -x test` |
| test | `./mvnw -B test` | `./gradlew test` |
| test_changed | `./mvnw -B test -Dtest={test_classes_csv} -Dsurefire.failIfNoSpecifiedTests=false` | `./gradlew test {gradle_tests}` |
| lint | `./mvnw -B verify -DskipTests` (checkstyle / spotbugs nếu đã cấu hình) | `./gradlew check -x test` |
| format | `./mvnw spotless:apply` (nếu có spotless) | `./gradlew spotlessApply` |

Ưu tiên wrapper (`mvnw`, `gradlew`) hơn lệnh cài sẵn.

## Cấu trúc

Theo package tính năng (ưu tiên) hoặc theo layer — **giữ đúng kiểu dự án đang dùng**:
```
src/main/java/<group>/<app>/
  <feature>/  XxxController · XxxService · XxxRepository · Xxx (entity) · dto/ · XxxMapper
  common/     exception/ (GlobalExceptionHandler), config/, security/, util/
src/main/resources/
  application.yml (+ application-<profile>.yml) · db/migration/ (Flyway V<n>__<mô tả>.sql)
src/test/java/...   # cùng package với lớp được test: XxxServiceTest, XxxControllerTest
```

## Convention mặc định

- Constructor injection (`final` field + `@RequiredArgsConstructor` hoặc constructor tay); không `@Autowired` lên field.
- Controller chỉ map request/response + validate (`@Valid`); nghiệp vụ trong Service; truy cập DB trong Repository.
- **Không** trả entity ra API — dùng DTO (record nếu Java ≥ 16) + mapper (MapStruct nếu dự án có).
- `@Transactional` ở tầng service, `readOnly = true` cho truy vấn.
- Lỗi: exception nghiệp vụ riêng + `@RestControllerAdvice` trả body thống nhất (ProblemDetail nếu Boot ≥ 3).
- Cấu hình qua `@ConfigurationProperties`, không rải `@Value`; secret từ biến môi trường.
- Log bằng SLF4J, tham số `{}` (không ghép chuỗi), không log dữ liệu nhạy cảm.

## Checklist implement

- Đổi entity / schema → file migration mới (`V<n>__<mô tả>.sql` / changeset). **Không** sửa migration đã chạy; không dùng `ddl-auto=update` ngoài local.
- Endpoint mới: validate (`@Valid`, `@NotNull`...), phân quyền (`@PreAuthorize` / SecurityFilterChain), mã HTTP đúng, có trong tài liệu API (springdoc nếu dự án dùng).
- Quan hệ JPA mặc định `LAZY`; truy vấn danh sách cần quan hệ → `JOIN FETCH` / `@EntityGraph`.
- Danh sách lớn → `Pageable`.
- Bean mới cấu hình qua `@Configuration`; property mới thêm vào `application.yml` + `sample-variable`.

## Checklist review

- Entity trả thẳng ra API / nhận thẳng từ request (mass assignment) — critical.
- Thiếu phân quyền ở endpoint không public — critical.
- Query native / JPQL ghép chuỗi — critical.
- N+1 (quan hệ LAZY truy cập trong vòng lặp), `FetchType.EAGER` mặc định — major.
- `@Transactional` trên method `private` hoặc gọi nội bộ trong cùng class (proxy không áp dụng) — major.
- Migration sửa file đã chạy / thiếu migration — critical.
- Bắt `Exception` rồi nuốt, hoặc trả stacktrace ra client — major.

## Test

- Unit: JUnit 5 + Mockito cho service (`@ExtendWith(MockitoExtension.class)`), không khởi động Spring context.
- Slice: `@WebMvcTest` cho controller (MockMvc), `@DataJpaTest` cho repository.
- Integration: `@SpringBootTest` + Testcontainers cho DB thật; hạn chế số lượng (chậm).
- Tên lớp `XxxTest` / `XxxTests` (hook tìm test theo tên này).

## Pitfall

- Boot 3: `javax.*` → `jakarta.*`; Spring Security 6 bỏ `WebSecurityConfigurerAdapter` → bean `SecurityFilterChain`.
- `equals` / `hashCode` của entity dùng Lombok `@Data` → vòng lặp quan hệ, lỗi Set — dùng `@Getter/@Setter`, equals theo id.
- `Optional.get()` không kiểm tra → dùng `orElseThrow`.
- Thời gian: `Instant` / `OffsetDateTime`, cấu hình `spring.jackson.time-zone` và timezone JDBC thống nhất.
