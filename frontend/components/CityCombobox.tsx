"use client";
import { useEffect, useMemo, useRef, useState } from "react";
import { CITIES } from "@/lib/cities";

export function CityCombobox({
  value,
  onChange,
  placeholder,
}: {
  value: string;
  onChange: (v: string) => void;
  placeholder?: string;
}) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState(value);
  const rootRef = useRef<HTMLDivElement>(null);
  const listRef = useRef<HTMLUListElement>(null);

  useEffect(() => setQuery(value), [value]);

  useEffect(() => {
    function onClickOutside(e: MouseEvent) {
      if (rootRef.current && !rootRef.current.contains(e.target as Node)) setOpen(false);
    }
    document.addEventListener("mousedown", onClickOutside);
    return () => document.removeEventListener("mousedown", onClickOutside);
  }, []);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    const list = q ? CITIES.filter((c) => c.toLowerCase().includes(q)) : CITIES;
    return list.slice(0, 60);
  }, [query]);

  function select(city: string) {
    onChange(city);
    setQuery(city);
    setOpen(false);
  }

  return (
    <div ref={rootRef} className="relative">
      <input
        className="input-field"
        value={query}
        placeholder={placeholder}
        onFocus={() => setOpen(true)}
        onChange={(e) => {
          setQuery(e.target.value);
          onChange(e.target.value);
          setOpen(true);
        }}
      />
      {open && filtered.length > 0 && (
        <ul
          ref={listRef}
          className="absolute z-20 mt-1 w-full max-h-64 overflow-y-auto card border border-ink-600 shadow-glow py-1"
        >
          {filtered.map((c) => (
            <li key={c}>
              <button
                type="button"
                onClick={() => select(c)}
                className={`w-full text-left px-3 py-2 text-sm hover:bg-amber/10 hover:text-amber ${
                  c === value ? "text-amber" : ""
                }`}
              >
                {c}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
