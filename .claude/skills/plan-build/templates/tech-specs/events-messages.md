# Tech Spec subsection — Events/Messages

Applies when there are queues or async processing. TDs with `Scope: Backend` that reference messaging (event bus, background jobs). Neste projeto (API síncrona) a subseção normalmente não se aplica.

````markdown
### Events/Messages

#### {event.name}

**Payload:**

```json
{ "field": "string", "userId": "uuid" }
```

**Producer:** `{ServiceName}` (per `{slug}/TD-XX`)
**Consumer:** `{WorkerName}` (per `{slug}/TD-XX`)
**Trigger:** {when/why this event fires}
**Delivery semantics:** {at-least-once | exactly-once | best-effort} (per `{slug}/TD-XX`)
````
