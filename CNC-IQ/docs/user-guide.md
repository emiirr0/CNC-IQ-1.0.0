# Operator guide

## Dashboard

The main view shows the selected machine's latest sample, current state, spindle/axis/production metrics, OEE estimate, recent cycles, active alarms, and anomaly records. The top right language button switches between Turkish and English; the selection is saved in the browser.

Read the data-source badge before acting. **Simulation** identifies digital-twin data. **Live PLC** appears only when telemetry originated from OpenPLC and the collector reports a connection. A disconnected or stale source is not evidence that the machine is stopped.

## Alarm acknowledgement

Acknowledgement records that an operator has seen an active alarm. It does not clear the PLC alarm, stop a machine, or replace the site's alarm response procedure. Operator/admin users see an **Acknowledge** control beside open alarms. The action is audit logged.

## Exporting production records

The OEE and production-history panels provide CSV downloads for the most recent telemetry samples and cycle history. API exports are bounded to at most 100,000 rows and create an audit event. Apply the site's data-handling rules before sharing export files.

## AI analysis

Use **Analyze telemetry** to request an on-demand read-only summary after an AI provider has been configured by an administrator. The gateway may be disabled. Review recommendations with a qualified technician; suggestions are not commands or safety instructions.

## OEE and anomaly limitations

Availability is estimated from telemetry samples. Performance uses the sample ideal cycle target, and quality is currently assumed to be 100% because no reject signal is available. Configure validated shift, planned-stop, ideal-cycle, and quality signals before using OEE for production decisions. Isolation Forest is a shadow-mode anomaly aid, not a diagnostic.
