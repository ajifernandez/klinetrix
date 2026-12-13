# Domain event contracts

Each `*.vN.schema.json` file defines one version of a durable domain event. Every message carries the common `envelope.v1.schema.json` fields: UUID `event_id`, exact `event_type`, `schema_version`, UTC `occurred_at`, `producer`, opaque `tenant_id`, `request_id`, and a typed `payload`.

Consumers validate both schemas before accepting an event. Additive optional fields may be introduced only when all current consumers remain compatible; a breaking payload change requires a new schema version and a deliberate consumer migration. Do not fetch patient or appointment data by ID from a notification consumer: producers provide only the recipient, template key, and timing/context needed for that message.

Payloads may contain personal data, and booking-verification URLs are bearer links. Keep clinical notes, diagnoses, and cancellation reasons out of these contracts; restrict broker access and retention, and give verification links short expirations. The Outbox is the recoverable source for pending events; RabbitMQ is internal to the Compose network, published deliveries are pruned after the configured retention, and dead-letter messages expire after 30 days.