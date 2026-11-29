import { ChevronDown, ToggleLeft, ToggleRight } from 'lucide-react'
import { Btn } from '../../components/ui'
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuSeparator, DropdownMenuTrigger } from '../../components/ui/dropdown-menu'
import { i18nT } from '../../i18n/t'

/**
 * The MCP Servers toolbar's bulk switch: All on and All off in one menu, so the
 * toolbar keeps two controls (this and Probe MCP servers). An item is offered
 * only with a handler, i.e. when it would stage something, and a disabled All on
 * points to each row's own switch; the trigger is disabled only while Apply
 * runs, so the menu's last line can always be read: it says which servers All
 * on turns back on, since a disabled item shows no tooltip.
 */
export default function McpSwitchAllMenu({ disabled, onAllOn, onAllOff }: {
  disabled: boolean
  onAllOn?: () => void
  onAllOff?: () => void
}) {
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild disabled={disabled}>
        <Btn data-testid="mcp-switch-all">
          <ToggleRight size={14} /> {i18nT('pages.overview.mcpTab.switch_all')} <ChevronDown size={12} />
        </Btn>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="max-w-[calc(100vw-1rem)]">
        <DropdownMenuItem disabled={!onAllOn} onSelect={onAllOn} data-testid="mcp-all-on">
          <ToggleRight size={13} className="shrink-0" />
          <span>{i18nT(onAllOn ? 'pages.overview.mcpTab.all_on' : 'pages.overview.mcpTab.all_on_none')}</span>
        </DropdownMenuItem>
        <DropdownMenuItem disabled={!onAllOff} onSelect={onAllOff} title={i18nT('pages.overview.mcpTab.all_off_help')} data-testid="mcp-all-off">
          <ToggleLeft size={13} className="shrink-0" />
          <span>{i18nT('pages.overview.mcpTab.all_off')}</span>
        </DropdownMenuItem>
        <DropdownMenuSeparator />
        <p className="max-w-[18rem] px-3 py-1.5 text-[12px] text-muted" data-testid="mcp-all-on-note">{i18nT('pages.overview.mcpTab.all_on_help')}</p>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
