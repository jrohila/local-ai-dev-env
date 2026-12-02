---
name: java-maven
description: Build, test, and run Java 25 Maven projects in the ide container using non-interactive Maven commands and container-safe ports.
---

# Java 25 & Maven Workflow

You are working in a Linux container with **Eclipse Temurin JDK 25** (`JAVA_HOME=/usr/lib/jvm/temurin-25-jdk-amd64`) and **Apache Maven 3.9.9** (`mvn`).

## Project & `pom.xml` Conventions
- Target **Java 25** in `pom.xml`:
  ```xml
  <properties>
    <maven.compiler.release>25</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>
  ```
- Prefer `./mvnw` if a Maven Wrapper exists in the project root; otherwise use `mvn`.
- Always pass **`-B` (batch mode)** to keep output clean and non-interactive:
  - Compile & test: `mvn -B test`
  - Package without tests: `mvn -B package -DskipTests`
  - Run main class: `mvn -B compile exec:java -Dexec.mainClass="com.example.Main"`

## Web Frameworks (Spring Boot / Javalin / Micronaut / Quarkus)
- `code-server` runs on internal port `18080` (never touch `18080`), so standard port `8080` is free for Java web apps and reachable at `http://localhost:8080/proxy/8080/`.
- For Spring Boot:
  ```bash
  mvn -B spring-boot:run
  ```

## Dependency Caching & Troubleshooting
- Local Maven repository is persisted at `/home/coder/.m2`.
- If a dependency resolution fails transiently, retry with `mvn -B -U test` to force snapshot/metadata updates.
- Always run `mvn -B test` after editing Java source files to verify compilation and tests pass.
