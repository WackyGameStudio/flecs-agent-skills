# 빌드 플래그 · Remote API · Shell · 관측성 레퍼런스

## 1. 주요 `FLECS_*` 빌드 플래그
- **커스텀 빌드**: `-DFLECS_CUSTOM_BUILD` 후 필요한 모듈만 `-DFLECS_SYSTEM -DFLECS_PIPELINE ...` 활성화 (또는 `-DFLECS_NO_*`로 제외).
- **멀티월드 & 성능/안전 플래그**:
  - `FLECS_MULTI_WORLD`: 복수 `flecs::world` 간 C++ 컴포넌트 ID 공유 (서버+클라이언트 동시 구동 시 필수).
  - `FLECS_CPP_NO_AUTO_REGISTRATION`: 미등록 컴포넌트 사용 시 패닉(C++ 조회 오버헤드 축소).
  - `FLECS_CREATE_MEMBER_ENTITIES`: 메타 멤버를 엔티티로 생성.
  - `FLECS_SCRIPT_MATH`: `.flecs` 스크립트 수학 함수/난수(`flecs.script.math`) 활성화.
  - `FLECS_SANITIZE`: 할당자/스토리지 검증 강화 (`flecs_no_addons`에는 미포함).
  - `FLECS_EXCLUSIVE_ACCESS`: 동시 접근 감시.

## 2. REST API & Explorer (`FLECS_REST`)
```cpp
world.import<flecs::stats>();
world.set<flecs::Rest>({}); // 기본 포트 27750; 프로덕션/보안 필요 시 {.readonly = true}
```
- 주요 엔드포인트:
  - `GET/PUT/DELETE /entity/<path>`, `GET/PUT/DELETE /component/<path>?component=C`
  - `PUT /toggle/<path>?enable=true|false[&component=C]`
  - `GET /query?expr=<FQL>&values=true&query_plan=true&query_profile=true`
  - `GET /world`, `/components`, `/queries`, `/tables`, `/type_info/<path>`
  - `GET /stats/world?period=1s|1m|1h|1d|1w`, `GET /stats/pipeline`
  - `GET /commands/capture`, `GET /commands/frame/<frame>` (지연 커맨드 프레임 캡처)
  - `PUT /action/shrink_memory`, `GET /call/<fn>?arg=val`, `PUT /script/<path>`
  - `PUT /shell/session`, `PUT /shell/session/<id>`

## 3. Stats, Metrics & Alerts
- **Stats**: `ecs_measure_system_time(world, true)` 활성화 후 `ecs_system_stats_get` / `ecs_pipeline_stats_get` / `ecs_memory_get`.
- **Metrics**: `world.metric<Gauge>(...)` (`Gauge`, `Counter`, `CounterIncrement`, `CounterId`).
- **Alerts**: `world.alert<Health>("LowHealth").message("...").severity(flecs::Warning).severity_filter<InCombat>(flecs::Error).build();` (`e.alert_count()`로 조회).
