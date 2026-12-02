# Flecs Script `v4.2.0` 문법 및 런타임 바인딩 레퍼런스

> **엄격 기준**: 아래 모든 `.flecs` 구문은 **Flecs `v4.2.0`** 파서(`world.script_run`) 기준으로 검증되었다. 웹사이트(`master`)에만 존재하는 `prop x: value(T)`, `next_frame()`, `delay()`, 스크립트 `event`/`emit`, 익명 `vector(...)`/`map(...)`/`array(...)` 타입은 `v4.2.0`에서 지원되지 않는다.

## 1. 헤더 · `@tree` · 엔티티 · 타입 정의 · 컴포넌트 대입
```flecs
module app.scene
include shared/materials   // 상대경로만 허용 (.. / 절대경로 금지)
using flecs.script.*

struct Position(x: f32, y: f32, z: f32)
struct Dropdown(label: string)
struct Item(label: string)
enum Kind(Crate, Tree, Creature)
bitmask Flags(Solid, Visible, Static)

// @tree 어노테이션은 반드시 엔티티/프리팹/템플릿 선언 바로 앞에 작성한다!
// 일반 엔티티 기본은 ChildOf, prefab/template 기본은 Parent.
@tree Parent
storage_root {
    bin_a {}
}

@tree ChildOf
prefab CratePrefab {
    Position: {0, 0, 0}    // 전체 대입 (미지정 필드 초기화)
    Kind: {Crate}
    lid { Position: {0, 1, 0} }
}

crate_01 : CratePrefab {
    Position = {x: 12}     // 부분 대입 (y, z 유지; 미보유 시 실패)
}

// Entity kinds & with 문 & 싱글턴
Dropdown("Select fruit") { Item("Apple") Item("Banana") }
with Flags(Solid) { crate_02 {} }
$ { TimeOfDay: { t: 0.5 } } // 싱글턴 설정
```

## 2. 변수, 표현식, 제어문 & Templates (`v4.2.0`)
- **변수**: `const x = 10`, `export const pi = 3.14`, `mut hover = false`, `export mut score = 0`.
- **표현식·연산**: `match x { 1: 10; 2: 20; _: 100 }`, `Game[Level].width`, `Player?[OnFire]`, `new Foo { ... }`, 문자열 보간 `"lot_{row}_{col}"`, 삼항 `? :`, 벡터 element-wise 연산, 어노테이션 `@brief`, `@name`.
- **제어문**: `if ... else if ... else ...`, `for i in 0..10`. (동일 스코프에서 같은 컴포넌트 전체 대입 `:`은 배타적 `if/else` 분기에서만 허용.)
- **Template + `template T` 인터페이스 + `async` (`v4.2.0` 검증 문법)**:
```flecs
using flecs.script

struct Facade(height: f32)
struct Height(value: f32)
template BrickFacade : Facade { box { Height: {height} } }

template Building {
    prop facade: template Facade = BrickFacade
    prop floors: i32 = 2
    mut active = false

    for i in 0..floors {
        "floor_{i}" { facade: {height: 2.5} }
    }

    async {
        while true {
            try {
                await on.activate(this)
                active = !active
            } catch {
                active = false
            }
        }
    }
}
```
- **템플릿 상속 & 부모 참조**: `template Button : HeadlessButton`, `template RadioButton : parent RadioGroup` (부모의 `prop`/`mut` 읽기·수정 가능).
- **Reactivity 핵심 규칙 (`v4.2.0`)**:
  - 미세 단위 의존성 추적(fine-grained reactivity): `const t = game[TimeOfDay]` 같은 입력이 바뀌면 스크립트 전체가 아니라 해당 값에 의존하는 분기·대입·반복 블록만 재실행된다.
  - **`prop` vs `mut` 재실행 차이**: 인스턴스의 `prop` 변경 시 `async` 블록이 처음부터 **재시작**되지만, `mut` 변경(또는 부모 `mut` 변경) 시에는 반응형 출력만 갱신되고 `async` 블록은 재시작되지 않는다.

## 3. C/C++ 스크립트 런타임 & 함수/비동기 바인딩
- **단발 실행**: `world.script_run("name", code)` / `world.script_run_file("scene.flecs")`
- **파싱 분리**: `auto s = world.script_parse(...)` (`ecs_script_eval`, `ecs_script_free`)
- **Managed Script**:
  ```cpp
  auto sc = world.script("Scene").filename("scene.flecs").run();
  // 핫 리로드 (파싱 실패 시 월드 무변경 + EcsScript::error 기록)
  if (world.script_update(sc, new_code) != 0) {
      const char *err = sc.get<flecs::Script>().error;
  }
  ```
- **함수·메서드·비동기(`FLECS_SCRIPT_ASYNC`)**:
  - `world.function("sum")...` (`ecs_function`), `world.method<T>("add")...` (`ecs_method`).
  - `ecs_async_function` → `ecs_script_future_resolve` / `ecs_script_future_reject_id` / `ecs_script_future_cancel` / `ecs_script_future_release`.
  - 입력 이벤트(`FLECS_SCRIPT_INPUT`): C에서 `ECS_IMPORT(world, FlecsScriptInput)` 임포트 및 `ecs_script_mouse_event` / `ecs_script_keyboard_event` / `ecs_script_tasks_progress` 연동.
- **변수 C/C++ 접근**: `world.const_var`, `world.get_const_var`, `world.mut_var`, `world.set_mut_var` (`ecs_script_vars_*` 포함).
- **내장 모듈 (`FLECS_DOC`, `FLECS_SCRIPT_MATH`, `FLECS_SCRIPT_PLATFORM`)**:
  - `flecs.script.math`: `cos`, `sin`, `lerp`, `smoothstep`, `clamp`, `perlin2`, `Rng`.
  - `flecs.meta.entity` doc 메서드: `doc_name()`, `doc_uuid()`, `doc_brief()`, `doc_detail()`, `doc_link()`, `doc_color()`.
  - `flecs.script.platform` (`FLECS_SCRIPT_PLATFORM`): `os` (`windows`/`linux`/`darwin`/`emscripten`), `compiler` (`msvc`/`clang`/`gcc`), `WINDOWS`/`POSIX`/`LINUX`/`DARWIN` 등 불리언 상수.
