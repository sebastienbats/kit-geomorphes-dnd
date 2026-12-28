'use client';
import { useState, useEffect } from 'react';
import { getMeteoBulletin } from '@/lib/api';
import { Cloud } from 'lucide-react';

export default function WeatherPanel({ worldId, continentId }: any) {
  const [bulletin, setBulletin] = useState('');
  useEffect(() => { getMeteoBulletin(worldId, continentId).then(setBulletin).catch(() => {}); }, [worldId, continentId]);

  return (
    <div className="p-4">
      <div className="bg-slate-900/50 rounded-lg p-4 border border-slate-700">
        <h3 className="text-sm font-bold text-cyan-300 mb-3 flex items-center gap-2">
          <Cloud className="w-4 h-4" /> Bulletin Météorologique
        </h3>
        <pre className="whitespace-pre-wrap text-xs text-slate-300 font-mono leading-relaxed max-h-[60vh] overflow-y-auto">{bulletin}</pre>
      </div>
    </div>
  );
}
