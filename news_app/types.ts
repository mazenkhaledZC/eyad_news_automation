export interface Position {
  x: number;
  y: number;
}

export interface Size {
  width: number;
  height: number;
}

export interface TextConfig {
  content: string;
  fontSize: number;
  color: string;
  position: Position;
  align: 'left' | 'center' | 'right';
}

export interface ImageLayer {
  file: File | null;
  previewUrl: string | null;
  position: Position;
  scale: number;
  rotation: number;
  opacity: number;
}
