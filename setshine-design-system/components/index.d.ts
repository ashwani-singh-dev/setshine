import type * as React from 'react';

export type IconName =
  | 'voice' | 'mic' | 'mic-off' | 'stop' | 'pause' | 'play' | 'send' | 'plus' | 'search'
  | 'chevron-down' | 'chevron-up' | 'chevron-right' | 'chevron-left' | 'check' | 'x' | 'copy' | 'retry'
  | 'settings' | 'history' | 'explore' | 'memory' | 'automation' | 'sidebar' | 'cloud' | 'device' | 'external'
  | 'alert' | 'info' | 'check-circle' | 'x-circle' | 'trash' | 'edit' | 'more' | 'speaker' | 'lock' | 'activity'
  | 'companion' | 'deep' | 'tutor' | 'brainstorm' | 'technical' | 'keyboard';

export interface IconProps extends React.SVGProps<SVGSVGElement> { name: IconName; size?: number; title?: string }
export declare function Icon(props: IconProps): React.ReactElement;
export interface MarkProps { size?: number; tone?: 'brand' | 'ink' }
export declare function Mark(props: MarkProps): React.ReactElement;

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary' | 'ghost' | 'danger';
  size?: 'sm' | 'md' | 'lg';
  icon?: IconName;
  iconRight?: IconName;
  loading?: boolean;
}
export declare function Button(props: ButtonProps): React.ReactElement;

export interface IconButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  icon: IconName;
  label: string;
  variant?: 'ghost' | 'secondary' | 'primary' | 'danger';
  size?: 'sm' | 'md' | 'lg';
  active?: boolean;
  tooltip?: boolean;
  shortcut?: string;
}
export declare const IconButton: React.ForwardRefExoticComponent<IconButtonProps & React.RefAttributes<HTMLButtonElement>>;

export interface InputProps extends Omit<React.InputHTMLAttributes<HTMLInputElement>, 'size'> {
  label?: string; hint?: string; error?: string; icon?: IconName; suffix?: React.ReactNode;
}
export declare function Input(props: InputProps): React.ReactElement;

export interface SelectOption { value: string; label: string; description?: string; disabled?: boolean; icon?: IconName }
export interface SelectProps {
  label?: string; value: string; options: SelectOption[]; onChange: (value: string) => void;
  placeholder?: string; disabled?: boolean; id?: string; width?: number | string; hideLabel?: boolean;
}
export declare function Select(props: SelectProps): React.ReactElement;

export interface SwitchProps { checked: boolean; onChange: (next: boolean) => void; label: string; disabled?: boolean; id?: string; hideLabel?: boolean }
export declare function Switch(props: SwitchProps): React.ReactElement;

export interface TooltipProps { content: React.ReactNode; shortcut?: string; side?: 'top' | 'bottom' | 'right'; children: React.ReactElement; open?: boolean }
export declare function Tooltip(props: TooltipProps): React.ReactElement;

export interface PopoverProps {
  trigger: React.ReactElement;
  children: React.ReactNode | ((close: () => void) => React.ReactNode);
  label: string;
  align?: 'start' | 'end';
  side?: 'bottom' | 'top';
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
  width?: number;
}
export declare function Popover(props: PopoverProps): React.ReactElement;

export type Status = 'available' | 'connecting' | 'loading' | 'not-installed' | 'not-configured' | 'unavailable' | 'error';
export interface StatusIndicatorProps { status: Status; label?: string; compact?: boolean }
export declare function StatusIndicator(props: StatusIndicatorProps): React.ReactElement;

export interface SkeletonProps { variant?: 'text' | 'block' | 'circle'; lines?: number; width?: number | string; height?: number | string; label?: string }
export declare function Skeleton(props: SkeletonProps): React.ReactElement;

export interface EmptyStateProps { icon?: IconName; title: string; description?: React.ReactNode; action?: React.ReactNode }
export declare function EmptyState(props: EmptyStateProps): React.ReactElement;

export interface ErrorStateProps { title: string; description?: React.ReactNode; action?: React.ReactNode; secondaryAction?: React.ReactNode; code?: string; layout?: 'inline' | 'panel' }
export declare function ErrorState(props: ErrorStateProps): React.ReactElement;

export interface ToastProps { tone?: 'neutral' | 'success' | 'warning' | 'danger' | 'info'; title: string; description?: React.ReactNode; action?: React.ReactNode; onDismiss?: () => void }
export declare function Toast(props: ToastProps): React.ReactElement;

export interface DialogProps {
  open: boolean; onClose: () => void; title: string; description?: React.ReactNode; children?: React.ReactNode;
  footer?: React.ReactNode; size?: 'sm' | 'md' | 'lg'; busy?: boolean; inline?: boolean; icon?: IconName; tone?: 'neutral' | 'warning' | 'danger';
}
export declare function Dialog(props: DialogProps): React.ReactElement | null;

export type VoiceState = 'idle' | 'listening' | 'transcribing' | 'thinking' | 'speaking' | 'interrupted' | 'error';
export interface VoiceOrbProps { state: VoiceState; level?: number; size?: number; onClick?: () => void }
export declare function VoiceOrb(props: VoiceOrbProps): React.ReactElement;

export interface AudioVisualizerProps { levels?: number[]; bars?: number; source?: 'mic' | 'playback'; paused?: boolean; height?: number; label?: string }
export declare function AudioVisualizer(props: AudioVisualizerProps): React.ReactElement;

export interface MessageBubbleProps {
  role: 'user' | 'assistant'; children: React.ReactNode; time?: string; spoken?: boolean;
  copyText?: string; onRetry?: () => void; failed?: boolean;
}
export declare function MessageBubble(props: MessageBubbleProps): React.ReactElement;

export interface StreamingMessageProps { text: string; state: 'streaming' | 'done' | 'stopped' | 'interrupted'; onStop?: () => void; speaking?: boolean }
export declare function StreamingMessage(props: StreamingMessageProps): React.ReactElement;

export type ActivityStatus = 'proposed' | 'awaiting' | 'running' | 'succeeded' | 'failed' | 'declined';
export interface ActivityItem { id: string; action: string; target?: string; status: ActivityStatus; time?: string; detail?: string }
export interface ActivityTimelineProps { items: ActivityItem[]; onReview?: (id: string) => void; compact?: boolean }
export declare function ActivityTimeline(props: ActivityTimelineProps): React.ReactElement;

export interface Mode { id: string; label: string; description: string; icon: IconName }
export declare const MODES: Mode[];
export interface ModeSelectorProps { value: string; onChange: (id: string) => void; modes?: Mode[]; compact?: boolean; hideDescription?: boolean }
export declare function ModeSelector(props: ModeSelectorProps): React.ReactElement;

export interface ComposerProps {
  value: string; onChange: (v: string) => void; onSubmit: (v: string) => void;
  mic?: 'off' | 'listening' | 'muted' | 'unavailable'; onMicToggle?: () => void;
  busy?: boolean; onStop?: () => void; placeholder?: string; disabled?: boolean; toolbar?: React.ReactNode;
}
export declare function Composer(props: ComposerProps): React.ReactElement;

export type ProviderId = 'ollama' | 'mlx' | 'openai' | 'anthropic' | 'gemini';
export declare const PROVIDERS: Record<ProviderId, { name: string; location: 'local' | 'cloud' }>;
export interface ProviderBadgeProps { provider: ProviderId; locationOnly?: boolean; fixture?: boolean }
export declare function ProviderBadge(props: ProviderBadgeProps): React.ReactElement;

export interface ModelEntry {
  id: string; provider: ProviderId; name: string; status: Status;
  capabilities?: string[]; resources?: string; note?: string; fixture?: boolean;
}
export interface ModelSelectorProps {
  models: ModelEntry[]; value?: string; onChange: (id: string) => void;
  onConfigure?: (id: string) => void; onManage?: () => void; align?: 'start' | 'end'; side?: 'top' | 'bottom';
}
export declare function ModelSelector(props: ModelSelectorProps): React.ReactElement;

export interface AppShellProps {
  sidebar: React.ReactNode; toolbar?: React.ReactNode; children: React.ReactNode;
  contextPanel?: React.ReactNode; contextOpen?: boolean; sidebarCollapsed?: boolean; height?: number | string;
}
export declare function AppShell(props: AppShellProps): React.ReactElement;

export type NavId = 'voice' | 'history' | 'explore' | 'memory' | 'automation' | 'settings';
export interface Conversation { id: string; title: string; when?: string }
export interface SidebarProps {
  active: NavId; onNavigate: (id: NavId) => void; onNewConversation: () => void;
  collapsed?: boolean; onToggleCollapsed?: () => void;
  recents?: Conversation[]; activeConversation?: string; onOpenConversation?: (id: string) => void; pendingApprovals?: number;
}
export declare function Sidebar(props: SidebarProps): React.ReactElement;

export interface SettingsRowProps { title: string; description?: React.ReactNode; children?: React.ReactNode; htmlFor?: string; stacked?: boolean; disabled?: boolean }
export declare function SettingsRow(props: SettingsRowProps): React.ReactElement;
export interface SettingsGroupProps { title?: string; description?: React.ReactNode; children: React.ReactNode }
export declare function SettingsGroup(props: SettingsGroupProps): React.ReactElement;

export interface PermissionDialogProps {
  open: boolean; action: string; target: React.ReactNode; explanation: React.ReactNode;
  sensitive?: boolean; status?: 'idle' | 'running' | 'failed'; error?: string;
  systemPermission?: { name: string; granted: boolean; onOpenSettings?: () => void };
  remember?: boolean; onRememberChange?: (v: boolean) => void;
  onConfirm: () => void; onCancel: () => void; inline?: boolean;
}
export declare function PermissionDialog(props: PermissionDialogProps): React.ReactElement | null;

declare global {
  interface Window {
    Setshine: {
      Icon: typeof Icon; Mark: typeof Mark; Button: typeof Button; IconButton: typeof IconButton; Input: typeof Input;
      Select: typeof Select; Switch: typeof Switch; Tooltip: typeof Tooltip; Popover: typeof Popover;
      StatusIndicator: typeof StatusIndicator; Skeleton: typeof Skeleton; EmptyState: typeof EmptyState; ErrorState: typeof ErrorState;
      Toast: typeof Toast; Dialog: typeof Dialog; VoiceOrb: typeof VoiceOrb; AudioVisualizer: typeof AudioVisualizer;
      MessageBubble: typeof MessageBubble; StreamingMessage: typeof StreamingMessage; ActivityTimeline: typeof ActivityTimeline;
      ModeSelector: typeof ModeSelector; Composer: typeof Composer; ProviderBadge: typeof ProviderBadge; ModelSelector: typeof ModelSelector;
      AppShell: typeof AppShell; Sidebar: typeof Sidebar; SettingsRow: typeof SettingsRow; SettingsGroup: typeof SettingsGroup;
      PermissionDialog: typeof PermissionDialog; MODES: typeof MODES; PROVIDERS: typeof PROVIDERS;
    };
  }
}
