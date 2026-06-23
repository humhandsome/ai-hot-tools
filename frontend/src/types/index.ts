export type ApiResponse<T> = {
  data: T;
};

export type AITool = {
  id: number;
  name: string;
  fullName: string;
  description: string;
  url: string;
  stars: number;
  forks: number;
  language: string | null;
  topics: string[];
  ownerAvatar: string;
  updatedAt: string;
  collectedAt: string;
};
