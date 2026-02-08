export default function FilterBar({ sortBy, onSortChange, filterType, onFilterChange, searchTerm, onSearchChange }) {
  return (
    <div className="flex flex-wrap items-center gap-5 px-7 py-5 border-b border-white/5">
      <select
        value={sortBy}
        onChange={(e) => onSortChange(e.target.value)}
        className="bg-transparent border border-white/8 rounded-lg px-4 py-2 text-sm text-white/50 outline-none hover:border-white/15 focus:border-white/25 cursor-pointer"
      >
        <option value="severity">Severity</option>
        <option value="distance">Distance</option>
        <option value="depth">Depth</option>
        <option value="type">Type</option>
      </select>

      <select
        value={filterType}
        onChange={(e) => onFilterChange(e.target.value)}
        className="bg-transparent border border-white/8 rounded-lg px-4 py-2 text-sm text-white/50 outline-none hover:border-white/15 focus:border-white/25 cursor-pointer"
      >
        <option value="all">All</option>
        <option value="metal_loss">Metal Loss</option>
        <option value="manufacturing">Mfg.</option>
      </select>

      <input
        type="text"
        placeholder="Search..."
        value={searchTerm}
        onChange={(e) => onSearchChange(e.target.value)}
        className="flex-1 min-w-[140px] bg-transparent border border-white/8 rounded-lg px-4 py-2 text-sm text-white/50 placeholder:text-white/15 outline-none focus:border-white/25"
      />
    </div>
  );
}
