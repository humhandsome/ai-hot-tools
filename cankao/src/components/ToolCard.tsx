import { AITool } from '../types';
import { Star, GitFork, ExternalLink, Calendar } from 'lucide-react';
import { motion } from 'motion/react';

interface ToolCardProps {
  tool: AITool;
  index: number;
}

export function ToolCard({ tool, index }: ToolCardProps) {
  // Format number to k (e.g. 1500 -> 1.5k)
  const formatNumber = (num: number) => {
    return num >= 1000 ? (num / 1000).toFixed(1) + 'k' : num.toString();
  };

  const formatDate = (dateStr: string) => {
    const date = new Date(dateStr);
    return date.toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' });
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4, delay: index * 0.05 }}
      whileHover={{ y: -4 }}
      className="bg-white/5 border border-white/10 rounded-2xl p-6 flex flex-col h-full hover:bg-white/10 transition-colors duration-200"
    >
      <div className="flex items-start justify-between mb-4">
        <div className="flex items-center gap-3">
          <img 
            src={tool.ownerAvatar} 
            alt={`${tool.fullName} owner`} 
            className="w-10 h-10 rounded-full bg-white/10"
            loading="lazy"
          />
          <div>
            <h3 className="text-lg font-medium text-white line-clamp-1" title={tool.name}>
              {tool.name}
            </h3>
            <p className="text-xs text-white/50 font-mono line-clamp-1" title={tool.fullName}>
              {tool.fullName}
            </p>
          </div>
        </div>
        <a 
          href={tool.url} 
          target="_blank" 
          rel="noopener noreferrer"
          className="text-white/40 hover:text-white transition-colors"
          title="View on GitHub"
        >
          <ExternalLink className="w-5 h-5" />
        </a>
      </div>

      <p className="text-sm text-white/70 mb-6 flex-grow line-clamp-3">
        {tool.description || 'No description provided.'}
      </p>

      <div className="space-y-4">
        <div className="flex flex-wrap gap-2">
          {tool.topics && tool.topics.length > 0 ? (
            tool.topics.map((topic) => (
              <span 
                key={topic} 
                className="px-2 py-1 bg-blue-500/10 text-blue-300 text-xs rounded-full"
              >
                {topic}
              </span>
            ))
          ) : tool.language ? (
            <span className="px-2 py-1 bg-blue-500/10 text-blue-300 text-xs rounded-full">
              {tool.language}
            </span>
          ) : null}
        </div>

        <div className="flex items-center justify-between text-xs text-white/50 font-mono pt-4 border-t border-white/5">
          <div className="flex items-center gap-4">
            <span className="flex items-center gap-1.5 transition-colors hover:text-yellow-400">
              <Star className="w-4 h-4" />
              {formatNumber(tool.stars)}
            </span>
            <span className="flex items-center gap-1.5">
              <GitFork className="w-4 h-4" />
              {formatNumber(tool.forks)}
            </span>
          </div>
          <span className="flex items-center gap-1.5">
            <Calendar className="w-4 h-4" />
            {formatDate(tool.updatedAt)}
          </span>
        </div>
      </div>
    </motion.div>
  );
}
