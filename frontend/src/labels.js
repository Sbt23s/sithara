// One place for badge colours, so every page shows the same status in the same colour
export const TYPE_TONE = { Life: "blue", Health: "green", Vehicle: "amber", Property: "red" };
export const CLAIM_TONE = { Pending: "blue", "Under Review": "amber", Approved: "green", Rejected: "red" };
export const RISK_TONE = { Low: "green", Medium: "amber", High: "red" };
export const COMPANY_TONE = { Verified: "green", "Verification Required": "amber", Unverified: "red" };
export const ROLE_TONE = { admin: "red", reviewer: "amber", user: "blue" };
export const daysTone = (d) => (d <= 7 ? "red" : d <= 30 ? "amber" : "blue");
export const daysText = (d) => (d < 0 ? "Expired" : d === 0 ? "Expires today" : d === 1 ? "1 day left" : `${d} days left`);
