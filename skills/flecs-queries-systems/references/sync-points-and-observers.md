# Sync Points, `detect_changes`, Staging & Observers (`Flecs v4.2.0`)

## 1. Staging, Sync Points, Multi-threading & `frame_begin`
- `world.progress()` 중 월드는 **Readonly**. `it.entity(i)`는 stage가 묶여 있지만, **컴포넌트에 저장된 핸들(`flecs::entity_view` 권장)** 은 반드시 `target.stage(it).destruct()` / `.add(...)`로 stage를 지정해야 한다.
- **Sync Point 어노테이션**:
  ```cpp
  world.system<const Position>("CullAndTag")
      .multi_threaded()
      .write<RenderVisible>()       // or .write(flecs::Wildcard) for destruct()
      .each([](flecs::entity e, const Position& p) {
          if (visible(p)) e.add<RenderVisible>();
          else e.remove<RenderVisible>();
      });
  ```
- **`run_pipeline()` + `multi_threaded()` 필수 규칙**: `world.run_pipeline(pip, dt)`를 `world.frame_begin(dt)` / `world.frame_end()` 없이 호출하면 워커 스레드에서 `it.delta_time()`이 `0`이 된다. 반드시 `frame_begin`/`frame_end`로 감싸거나 `set_pipeline` + `progress(dt)`를 사용한다.
- **Immediate System (`.immediate()`)**: 단일 스레드 실행. `it.entity(i)` 변이는 여전히 `it.stage()`로 defer하고, 타 엔티티 즉시 변이만 `it.world()`를 사용한다.
- **디버깅**: `flecs::log::set_level(1);` → 스케줄러가 삽입하는 `merge` (sync point) 위치를 로그로 즉시 확인 가능.

## 2. Change Tracking (`detect_changes`) 표준 패턴 (`v4.2.0` 공식 예제 기준)
- **`it.skip()`은 `inout`/`out` term을 가진 Writer가 `run()` 안에서 호출**해야 해당 테이블의 dirty 카운터 상승을 막는다.
- **Reader는 `const` (`[in]`) + `.detect_changes()`** 로 만들고, `if (q_watch.changed())`일 때 끝까지 순회하며 `it.changed()`로 변경 테이블만 처리해 카운터를 리셋한다(`break` 시 `it.fini()`).

```cpp
// Reader (반드시 const / In으로 선언)
auto q_watch = world.query_builder<const Position>().detect_changes().build();

// Writer (수정하지 않은 테이블은 run() 안에서 it.skip() 호출)
auto q_write = world.query_builder<const Dirty, Position>()
    .term_at(0).up(flecs::IsA)
    .build();

q_write.run([](flecs::iter& it) {
    while (it.next()) {
        auto dirty = it.field<const Dirty>(0);
        auto pos = it.field<Position>(1);
        if (!dirty->value) {
            it.skip(); // dirty 카운터 갱신 방지 (조기 종료 시 it.fini(); break;)
            continue;
        }
        for (auto i : it) { pos[i].x += 1.0f; }
    }
});

// Sync loop (끝까지 순회해 dirty 상태 리셋)
if (q_watch.changed()) {
    q_watch.run([](flecs::iter& it) {
        while (it.next()) {
            if (!it.changed()) continue;
            // 변경된 테이블만 처리
        }
    });
}
```

## 3. Observers, `yield_existing`, 전파/포워딩 & Custom Events

### 3.1 `yield_existing()` 동작 규칙 (`ObserversManual`)
| 지정 이벤트 | 발동 시점 | 추가 플래그 |
| :--- | :--- | :--- |
| `flecs::OnAdd` | 옵저버 **생성 시** 이미 매칭된 엔티티에 대해 즉시 발동 | `EcsObserverYieldOnCreate` |
| `flecs::OnSet` | 옵저버 **생성 시** 이미 매칭된 엔티티에 대해 즉시 발동 | `EcsObserverYieldOnCreate` |
| `flecs::OnRemove` | 생성 시가 아니라 **옵저버 삭제 시** 매칭 엔티티에 대해 발동 | `EcsObserverYieldOnDelete` |

*(참고: `yield_existing()`과 `EcsObserverYieldOnCreate`/`Delete` 플래그는 동시 지정 금지.)*

### 3.2 Monitor, Propagation, Forwarding, Filter, Inversion
- **Hooks vs Observers**: Hook은 1개/타입/단일컴포넌트/고속/값수정 가능; Observer는 다수/멀티텀·태그·커스텀이벤트/직접변이 금지.
- **Monitor (Enter/Leave)**:
  ```cpp
  world.observer<const VrHovered>()
      .event(flecs::Monitor) // 단독 지정만 허용, DontFragment 컴포넌트 불가!
      .each([](flecs::iter& it, size_t i, const VrHovered&) {
          if (it.event() == flecs::OnAdd)      on_enter(it.entity(i));
          else if (it.event() == flecs::OnRemove) on_leave(it.entity(i));
      });
  ```
- **Filter term (`.filter()`)**: 옵저버 쿼리에서 조건 검사만 하고 이벤트 트리거를 막을 때 지정(고정 소스 `.src(Game)` 결합 시 필수).
- **Propagation (`Self|Up`) vs Forwarding (`Up`)**:
  - Propagation (`.term_at(1).parent()` 등 `Self|Up` + `Traversable` 관계): 부모에 `OnSet` 등 발생 시 자식으로 하향 푸시(자체 보유 자식에서 중단).
  - Forwarding (`Up`): 관계(`ChildOf`/`IsA`) 연결/해제 시 부모에서 상속되는 `OnAdd`/`OnRemove`를 생성해 자식에게 전달(`OnSet` 포워딩은 `IsA` 추가 시에만 지원).
- **Event Downgrading & Inversion**: `OnSet` 옵저버에 태그 term이 있으면 `OnAdd`로 다운그레이드됨. `!Tag` (`Not`) term은 이벤트를 반전(`OnAdd`↔`OnRemove`, `OnSet`→`OnRemove`)시키되 `it.event()`는 등록된 원래 이벤트임.
- **실행 순서**: 옵저버 간 순서·엔티티 간 전달 순서·`OnAdd`/`OnRemove` 배칭 순서는 미정이며, `OnSet`과 Custom Event는 발생 순서를 유지한다.

### 3.3 Custom & Entity Events
- `widget.observe<Click>([](flecs::entity src){...})` / `widget.observe([](Resize& r){...})`
- 즉시: `widget.emit<Resize>({100, 200});` / 스테이지 지연: `widget.stage(stage).enqueue<Resize>({100, 200});`
