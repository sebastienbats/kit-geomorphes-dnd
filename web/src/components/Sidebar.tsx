'use client';

import type { PanelTab } from '@/lib/types';
import { Users, BookOpen, Scroll, Cloud, Swords, Castle, Zap, X } from 'lucide-react';
import PNJPanel from './panels/PNJPanel';
import ChroniclePanel from './panels/ChroniclePanel';
import QuestPanel from './panels/QuestPanel';
import WeatherPanel from './panels/WeatherPanel';
import BattlePanel from './panels/BattlePanel';
import DungeonPanel from './panels/DungeonPanel';
import MJPanel from './panels/MJPanel';

const TABS: { key: PanelTab; label: string; icon: any; color: string }[] = [
  { key: 'pnj', label: 'PNJ', icon: Users, color: 'text-purple-400' },
  { key: 'chronicle', label: 'Chroniques', icon: BookOpen, color: 'text-amber-400' },
  { key: 'quests', label: 'Quêtes', icon: Scroll, color: 'text-blue-400' },
  { key: 'weather', label: 'Météo', icon: Cloud, color: 'text-cyan-400' },
  { key: 'battles', label: 'Combats', icon: Swords, color: 'text-red-400' },
  { key: 'dungeons', label: 'Donjons', icon: Castle, color: 'text-emerald-400' },
  { key: 'mj', label: 'MJ', icon: Zap, color: 'text-yellow-400' },
];

interface Props {
  worldId: string;
  continentId: number;
  activeTab: PanelTab;
  setTab: (t: PanelTab) => void;
  onClose?: () => void;
}

export default function Sidebar({ worldId, continentId, activeTab, setTab, onClose }: Props) {
  return (
    <div className="flex flex-col h-full">
      {/* Onglets */}
      <div className="flex border-b border-slate-700 overflow-x-auto flex-shrink-0">
        {TABS.map(t => {
          const Icon = t.icon;
          return (
            <button key={t.key} onClick={() => setTab(t.key)}
              className={`flex-1 min-w-[60px] px-2 py-3 text-xs font-semibold transition-colors border-b-2 ${
                activeTab === t.key ? 'border-blue-500 text-white bg-slate-900/50' : 'border-transparent text-slate-400 hover:text-white'
              }`}>
              <Icon className={`w-4 h-4 mx-auto mb-1 ${activeTab === t.key ? t.color : ''}`} />
              {t.label}
            </button>
          );
        })}
        {onClose && (
          <button onClick={onClose} className="px-3 text-slate-400 hover:text-white lg:hidden">
            <X className="w-4 h-4" />
          </button>
        )}
      </div>

      {/* Contenu */}
      <div className="flex-1 overflow-y-auto">
        {activeTab === 'pnj' && <PNJPanel worldId={worldId} continentId={continentId} />}
        {activeTab === 'chronicle' && <ChroniclePanel worldId={worldId} continentId={continentId} />}
        {activeTab === 'quests' && <QuestPanel worldId={worldId} continentId={continentId} />}
        {activeTab === 'weather' && <WeatherPanel worldId={worldId} continentId={continentId} />}
        {activeTab === 'battles' && <BattlePanel worldId={worldId} continentId={continentId} />}
        {activeTab === 'dungeons' && <DungeonPanel worldId={worldId} continentId={continentId} />}
        {activeTab === 'mj' && <MJPanel worldId={worldId} continentId={continentId} />}
      </div>
    </div>
  );
}
