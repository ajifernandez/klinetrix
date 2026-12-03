# Video provider options for Telemed

**Last validated:** 2026-12-03

## Recommendation

Jitsi's external audio/video failure in the current home-server deployment is a reason to stop treating self-hosted Jitsi as the only option, not proof that Jitsi itself is unsuitable. The browser reached signaling but WebRTC ICE did not establish media in the reported external tests. A managed video provider can remove the requirement to operate the media bridge and UDP forwarding on the home network; it cannot guarantee every clinic network will allow real-time media, so test from mobile and restrictive networks before offering the feature.

For Telemed's next synthetic-data pilot:

1. **Fastest temporary fallback:** create a normal Zoom meeting through a clinic/platform host account and open its join link. This is the least integrated experience and requires a licensed/managed host account; it is useful for validating the consultation workflow, not as the final in-app product.
2. **Best product-native shortlist:** run a small proof of concept with **Whereby Embedded** and **Digital Samba Embedded**. Both are designed to put a third-party video experience inside a product. Digital Samba is a Spanish vendor and publicly describes EU-hosted infrastructure; verify those claims and the exact contractual scope directly before making a data-residency promise.
3. **Zoom-branded/infrastructure option:** evaluate **Zoom Meeting SDK** if keeping the familiar Zoom meeting experience matters, or **Zoom Video SDK** if Telemed should own the UI and session lifecycle. These are different products; Video SDK is not simply an embedded ordinary Zoom meeting.

Do not enable or sell the video add-on until a call has passed audio, video, reconnect, mobile-browser, and external-network checks. Keep the current Jitsi path available only as a development/test option until a replacement is selected.

## What the repository currently assumes

- `backend/app/api/video.py:17-57` creates a Jitsi room, stores `jitsi_room_name` and `jitsi_room_url`, and returns a Jitsi domain. `:60-88` completes and meters the call; `:91-125` returns Jitsi-specific room information.
- `frontend/app/video-room/page.tsx:17-29,36-59` loads `external_api.js` from the configured Jitsi host and constructs `JitsiMeetExternalAPI` directly.
- `backend/app/services/video_rooms.py:4-6` generates an unpredictable room name. Preserve equivalent access control and non-guessable room/session credentials when changing providers; do not expose provider secrets in browser code or URLs that can be reused indefinitely.

Therefore this is **not a domain/URL swap**. A provider-native integration should add a server-side adapter for room/session creation and short-lived participant credentials, then have the frontend load that provider's SDK. Keep Telemed responsible for authorization, consultation status, audit attribution, and usage reporting. Avoid persisting provider-specific concepts in new API responses; use generic fields such as provider, session reference, join credential, and expiry, with secrets returned only to the authorized participant.

## Options

| Option | Suitable use | Advantages | Trade-offs |
|---|---|---|---|
| Zoom Meeting link / Meeting SDK | Quick fallback or Zoom-branded embedded meeting | Familiar to many clinicians; meeting link can be issued without building a custom media UI. The official SDK comparison describes Meeting SDK as embedding a customized Zoom-branded meeting client. | A regular meeting can take the user out of Telemed; host account/licensing and scheduling need an owner. SDK embed still needs integration and Zoom account credentials. Less control over a seamless patient journey. |
| Zoom Video SDK | Telemed-branded in-app consultation | Custom UI and session-based API; Zoom offers a web SDK and UI Toolkit. | Requires an actual SDK integration, server-generated authorization, session management, usage monitoring, and evaluation of the developer plan. It is not the standard Zoom Meetings service. |
| Whereby Embedded | Fast embedded video proof of concept | Purpose-built API/SDK and branded embed; the published Build pricing page lists usage-based participant minutes. | Confirm media/data region, subprocessors, DPA, retention, and clinical-data configuration contractually. Published pricing and included minutes can change. |
| Daily Video SDK | Developer-oriented embedded calls | React/web SDK and a prebuilt UI path; published pricing is pay-as-you-go by participant-minute with an initial monthly allowance. | Usage grows with participants × call duration; confirm regional processing, DPA, support/SLA, and any recording/transcription charges. |
| Digital Samba Embedded | EU-focused, white-label embedded calls | Spanish provider with API/SDK; the vendor describes EU/EEA hosting and product embedding. | Verify data-location and subprocessor commitments in the contract and current technical documents; do not infer legal compliance from vendor marketing. Obtain a quote/current pricing. |
| LiveKit Cloud / self-hosted | Engineering-led custom real-time stack | Cloud removes media-server operation; open-source server allows self-hosting and control. | More integration/operations than a prebuilt embed; self-hosting returns responsibility for NAT, TURN, monitoring, and scaling. Pricing/allowances vary by plan and should be checked directly. |

## Public pricing snapshot

The following is a vendor-page snapshot from 2026-12-03, not a quote or a price commitment:

- Zoom's Video SDK fact sheet describes 10,000 free SDK minutes per month and $0.0035 per minute afterwards. Confirm exactly how Zoom counts billable usage and how this maps to Telemed's consultation-minute add-on before modelling margin.
- Daily lists 10,000 free participant-minutes per month, then $0.004 per participant-minute at its initial paid tier, with graduated volume discounts.
- Whereby Embedded lists a $10.99/month Build plan with 2,000 participant-minutes included and $0.0042 per additional participant-minute.

These meters are not automatically equivalent. For a two-person, 30-minute consultation, participant-minute pricing generally counts 60 participant-minutes. Recording, transcription, storage, taxes, support, and minimum commitments can add cost. Re-check the vendor's current official pricing page before a decision.

## Privacy and operational gate

Before processing real patient information, obtain and review the vendor's DPA, subprocessor list, processing and media regions, retention/deletion terms, breach process, access controls, and support/SLA commitments. Decide whether recording, transcription, chat persistence, analytics, or AI features are off by default; they may process additional clinical data. Assess international transfers and the clinic/platform controller-processor roles with qualified counsel. A HIPAA/BAA claim is not a substitute for this EU/Spanish assessment.

Use only synthetic data during the proof of concept. Test both parties from distinct external networks and on mobile Safari/Chrome, verify audio/video and reconnect, and confirm the provider's TURN/relay fallback. Measure monthly vendor usage from actual calls before setting Telemed overage prices.

## References

- [Zoom Video SDK and Meeting SDK comparison](https://support.zoom.com/hc/en/article?id=zm_kb&sysparm_article=KB0064689)
- [Zoom Video SDK for web](https://developers.zoom.us/docs/video-sdk/web)
- [Zoom Video SDK fact sheet and developer pricing](https://developers.zoom.us/blog/video-sdk-fact-sheet)
- [Daily Video SDK pricing](https://www.daily.co/pricing/video-sdk)
- [Whereby Embedded pricing](https://whereby.com/information/embedded/pricing)
- [Digital Samba healthcare video API overview](https://www.digitalsamba.com/blog/best-gdpr-compliant-video-apis-for-healthcare) — vendor-authored; verify every claim in current contract/security documentation.