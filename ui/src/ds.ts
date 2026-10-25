// One import point for the vendored design system (components and their types).
// The files in ./design-system are copied verbatim from setshine-design-system/;
// run `make sync-design-system` after the system changes instead of editing them.
export * from './design-system';
export type { IconName } from './design-system/icons';
export type { ButtonProps, SelectOption, Status } from './design-system/primitives';
export type { VoiceState } from './design-system/voice';
export type { ActivityItem, ActivityStatus, Mode } from './design-system/conversation';
export type { ModelEntry, ProviderId } from './design-system/providers';
export type { NavId, Conversation } from './design-system/layout';
