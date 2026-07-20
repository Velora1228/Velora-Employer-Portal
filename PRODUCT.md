# Product

## Register

product

## Platform

web

## Users
The primary users are employer-side administrators — HR, finance, and benefits owners at the client companies that offer Velora's salary-advance program to their workforce. They arrive already responsible for a benefit their employees depend on, and they need to understand its health at a glance and act on it without specialist training. Their job to be done is to operate the program end to end: watch portfolio health (outstanding advances, repayment performance, delinquency, exposure), keep the employee roster and employment data accurate, and review the advance-request pipeline through to decisions and repayments. This is a full operations hub for one tenant, not a single-purpose report. Each company sees only its own data; the platform is multi-tenant with database-enforced isolation, so the portal is always scoped to the signed-in employer.

## Product Purpose
The employer portal is where a client company runs its employer-sponsored salary-advance benefit day to day. It surfaces the portfolio intelligence, workforce data, and decision history that the Velora backend already produces, and turns them into something an employer admin can monitor and act on. Success is an admin who can answer "how is our advance program doing, and is anything wrong?" in seconds, keep their roster clean enough that downstream recommendations stay sound, and trust every number they see because it traces back to an auditable, versioned record. Internal model performance and platform operations belong to a separate audience and a separate surface — the employer portal deliberately shows the employer's world only.

## Positioning
The trusted operating system for employer-sponsored salary advances.

## Brand Personality
Trustworthy, modern, and enterprise-grade. The voice is calm, exact, and institutional — the tone of a serious financial system that a company stakes its employees' wellbeing on. It never sells, hypes, or gamifies; it informs and reassures. Confidence comes from clarity and precision, not decoration.

## Anti-references
Do not look like a consumer payday or BNPL app — nothing gamified, pushy, or debt-normalizing; this is an employer-controlled benefit, not a lure. Do not look like a legacy enterprise HR/HRIS portal — no clunky, dated, dense-gray form-ERP feel. Do not look like a crypto or trading dashboard — no neon, hype, or speculative-finance styling.

## Design Principles
Trust through transparency — every figure on screen should be traceable to the evidence and versioned record behind it; the portal earns confidence by making its reasoning legible, not by asserting it.

Control without exposure — the employer should always feel in command of the program and clear that its risk is bounded; surface the levers and the limits, never the anxiety.

Serious money, calm surface — density serves comprehension, not intimidation; a data-rich operations hub should read as composed and unhurried, letting the important signal rise above the detail.

Explainability end to end — reflect the backend's own discipline (immutable, auditable, as-of-any-date records) in the interface, so decisions and outcomes can always be understood and defended.

Legibility is the feature — the product is the data; hierarchy, spacing, and typography exist to make complex financial state instantly readable, especially the states that signal trouble.

## Accessibility & Inclusion
Target WCAG 2.1 AA across the portal. Because the surface is financial and status-heavy, never encode meaning (delinquency, risk, approval state) in color alone — pair it with text, shape, or iconography so it survives color-blindness and grayscale. Honor `prefers-reduced-motion` with a non-animated alternative for every transition.
