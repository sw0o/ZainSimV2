import { BarChart3, CalendarCheck, ClipboardList, FlaskConical, LayoutDashboard, ListChecks, Settings, Sparkles, Target, type LucideIcon } from 'lucide-react'
import type { ReactNode } from 'react'

export type TourStep = {
  id: string
  /** `data-tour` value of the element to highlight. No target: the card sits in the middle of the screen. */
  target?: string
  icon: LucideIcon
  title: string
  body: ReactNode
  /** Short facts shown as chips under the text. */
  facts?: string[]
}

/** The guided tour. Keep every step short: one idea, two or three sentences. */
export const STEPS: TourStep[] = [
  {
    id: 'welcome', icon: Sparkles, title: 'Welcome to ZainSim',
    body: <>A CCNA assessment that measures what you can actually do, not just what you recognise. This tour takes about a minute and shows where everything lives.</>,
    facts: ['Runs only on this Mac', 'Jeremy’s IT Lab notes, pp. 1–204'],
  },
  {
    id: 'dashboard', target: '/', icon: LayoutDashboard, title: 'Dashboard',
    body: <>Your home screen. It shows your latest technical and practical scores, active study time, and a <strong>Resume</strong> card whenever an attempt is still open.</>,
  },
  {
    id: 'assessments', target: '/assessments', icon: ClipboardList, title: 'Assessments',
    body: <>Three independent trials with the same blueprint and different tasks, plus a <strong>Mixed exam</strong> drawn from the whole bank. Every exam has at least 120 tasks and changes on each attempt.</>,
    facts: ['Try Mode: pause, hints, checking', 'Exam Mode: 240 min, no feedback', 'Certification sim: one clock, review screen'],
  },
  {
    id: 'inside', target: '/assessments', icon: ListChecks, title: 'Inside an attempt',
    body: <>Questions mix single and multiple choice, drop-downs, drag and drop, exhibits, and live device consoles where you configure and troubleshoot. Your answers save as you go.</>,
    facts: ['⌥N next', '⌥P previous', '⌥F flag', '⌥U not sure'],
  },
  {
    id: 'study', target: '/study', icon: CalendarCheck, title: 'Study plan',
    body: <>Questions you miss come back for spaced review on a schedule. Keep a daily streak, and print a progress report or save it as PDF.</>,
  },
  {
    id: 'skills', target: '/skills', icon: BarChart3, title: 'Skills',
    body: <>Every task maps to skills. A skill only counts as evidence when you answered it on first exposure, without hints or checking, and each label shows the rule that set it. Filter to <strong>gaps</strong> to see what to study next.</>,
  },
  {
    id: 'results', target: '/benchmarks', icon: Target, title: 'Results and benchmarks',
    body: <>After you submit, the results page splits your technical and practical scores and lets you review every task with its explanation. Benchmarks compare you with ZainSim’s own standards, not Cisco’s passing score.</>,
  },
  {
    id: 'labs', target: '/labs', icon: FlaskConical, title: 'Lab engine',
    body: <>See what runs behind the device consoles, and open a free practice sandbox. Sandbox work is never graded, so experiment as much as you like.</>,
  },
  {
    id: 'settings', target: '/settings', icon: Settings, title: 'Settings',
    body: <>Switch between dark and light, download a backup of your data or restore one, and replay this tour whenever you want.</>,
  },
]
